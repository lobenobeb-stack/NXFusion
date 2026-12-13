"""Sequential Studio builds. Only validated build selections survive a restart."""
from contextlib import ExitStack
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Callable

LIMIT = 64
MAX_BYTES = 512 * 1024


@dataclass(frozen=True)
class Selection:
    source: str
    title: str
    version: str
    output: str
    backend: str
    target: str

    def __post_init__(self):
        from .next_windows import CHIPS
        for value in (self.source, self.output):
            if (not isinstance(value, str) or not value.isprintable() or len(value) > 4096
                    or not Path(value).is_absolute() or '..' in Path(value).parts
                    or value.startswith(('//', '\\\\'))):
                raise ValueError('Select a local path for queued builds.')
        if not isinstance(self.title, str) or not re.fullmatch(r'(?:[a-fA-F0-9]{16})?', self.title):
            raise ValueError('Invalid queued title ID.')
        if not isinstance(self.version, str) or not re.fullmatch(r'(?:auto|v(?:0|[1-9][0-9]{0,9}))?', self.version.lower()):
            raise ValueError('Invalid queued version.')
        if self.backend == 'windows':
            if self.target not in CHIPS or self.target == 'a13':
                raise ValueError('Unsupported Windows build target.')
        elif self.backend != 'mac' or self.target not in ('ios', 'mac-app'):
            raise ValueError('Unsupported Mac build target.')

    @property
    def label(self):
        return f'{self.backend} · {self.target} · {Path(self.source).name} · {self.version or "Auto"}'


@dataclass(frozen=True)
class Item:
    label: str
    work: Callable | None
    selection: Selection | None = None

    @classmethod
    def recover(cls, data):
        spec = Selection(**data)
        return cls(spec.label, None, spec)


class BuildQueue:
    def __init__(self, folder=None):
        self.pending = []
        self.active = self.failed = None
        self.history = []
        self._lease = ExitStack()
        self.path = None
        if folder is not None:
            # Reuse the platform's process lock in a separate directory. A crash
            # releases it, and opening Studio twice cannot lose another writer's jobs.
            if os.name == 'nt':
                from .next_windows import lock
            else:
                from .mac077 import lock
            self.path = Path(folder) / 'queue.json'
            try:
                self._lease.enter_context(lock(self.path.parent))
                self._restore()
            except BaseException:
                self.close()
                raise

    def close(self):
        self._lease.close()

    def _restore(self):
        path = self.path
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Expected a regular queue file.')
        if not path.exists():
            return
        with path.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        try:
            if len(raw) > MAX_BYTES:
                raise ValueError
            data = json.loads(raw.decode('utf-8'))
            if (not isinstance(data, dict) or set(data) != {'schema', 'pending', 'active', 'failed'}
                    or type(data['schema']) is not int or data['schema'] != 1):
                raise ValueError
            entries = data['pending']
            if not isinstance(entries, list) or len(entries) + int(data['active'] is not None) > LIMIT:
                raise ValueError
            if data['active'] is not None:
                entries.insert(0, data['active'])
            self.pending = [Item.recover(row) for row in entries]
            if data['failed'] is not None:
                self.failed = Item.recover(data['failed'])
        except (ValueError, TypeError, RecursionError):
            raise ValueError('Invalid queue.json. Move it aside and reopen Studio to start a new queue.') from None

    def _save(self):
        if self.path is None:
            return
        def encode(item):
            return asdict(item.selection) if item is not None else None
        record = dict(schema=1, active=encode(self.active), failed=encode(self.failed),
                      pending=[encode(item) for item in self.pending])
        raw = json.dumps(record, ensure_ascii=False).encode('utf-8')
        if len(raw) > MAX_BYTES:
            raise ValueError('Queue metadata limit reached.')
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                os.replace(temp, self.path)
            finally:
                stream.close()
                temp.unlink(missing_ok=True)

    def _commit(self, pending, active, failed):
        previous = self.pending, self.active, self.failed
        self.pending, self.active, self.failed = pending, active, failed
        try:
            self._save()
        except (OSError, ValueError):
            self.pending, self.active, self.failed = previous
            raise

    def add(self, label, work, selection=None):
        if len(self.pending) + int(self.active is not None) >= LIMIT:
            raise ValueError('Queue limit is 64 builds.')
        if not isinstance(label, str) or not label or not callable(work):
            raise ValueError('Invalid build.')
        if self.path and not isinstance(selection, Selection):
            raise ValueError('Queued builds need a validated selection.')
        self._commit(self.pending + [Item(label, work, selection)], self.active, self.failed)

    def move(self, index, delta):
        target = index + delta
        if delta in (-1, 1) and 0 <= index < len(self.pending) and 0 <= target < len(self.pending):
            items = self.pending.copy()
            items[index], items[target] = items[target], items[index]
            self._commit(items, self.active, self.failed)

    def remove(self, index):
        if 0 <= index < len(self.pending):
            self._commit(self.pending[:index] + self.pending[index+1:], self.active, self.failed)

    def take(self):
        if self.active is not None or not self.pending:
            return None
        self._commit(self.pending[1:], self.pending[0], self.failed)
        return self.active

    def finish(self, success):
        if self.active is None:
            raise RuntimeError('No active queue job')
        item = self.active
        self._commit(self.pending, None, self.failed if success else item)
        self.history = (self.history + [(item.label, 'Complete' if success else 'Failed')])[-64:]

    def retry_failed(self):
        if self.active is not None or self.failed is None or len(self.pending) >= LIMIT:
            return False
        self._commit([self.failed] + self.pending, None, None)
        return True
