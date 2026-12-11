"""Build reliability helpers for the Mac backend (no Apple SDK required to test)."""
import errno
import json
import os
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path

GIB = 1024 ** 3
MIN_FREE = 512 * 1024 ** 2
MARKER = '.nxfusion-validated-cache.json'


def redact(value, keys=None):
    text = str(value)
    if keys:
        for secret in {str(keys), str(Path(keys).expanduser().resolve())}:
            if secret and secret != '.':
                text = text.replace(secret, '<local key file>')
    return text


def failure_kind(exc, stage):
    text = str(exc).lower()
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC or 'no space left' in text or 'not enough free' in text:
        return 'storage'
    if 'jetsam' in text or 'out of memory' in text or 'cannot allocate memory' in text:
        return 'memory'
    if 'compiler' in text and 'metal' in text or stage == 'toolchain':
        return 'toolchain'
    if stage == 'input':
        return 'input_or_profile'
    if stage == 'validation':
        return 'artifact_validation'
    if stage == 'compile':
        return 'compiler_or_runtime'
    return stage


def storage_check(path, input_bytes, emit=print, *, disk_usage=shutil.disk_usage):
    """A hard low-space floor and advisory estimate, not a game-size guarantee."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    free = disk_usage(path).free
    estimate = max(GIB, input_bytes + 10 * GIB)
    emit(f'[Storage] {free / GIB:.2f} GiB free; advisory estimate {estimate / GIB:.2f} GiB')
    if free < MIN_FREE:
        raise OSError(errno.ENOSPC, 'Not enough free storage to begin a build', str(path))
    if free < estimate:
        emit('[Warning] Free space may be insufficient for extraction, shader compilation and output. Actual requirements vary.')
    return {'free_bytes': free, 'advisory_bytes': estimate, 'minimum_bytes': MIN_FREE}


def _atomic_json(path, data):
    path = Path(path)
    fd, temp = tempfile.mkstemp(prefix='.cache-marker-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def begin_cache(parent, identity, emit=print):
    """Reuse only a cache marked after a validated build; preserve suspect data."""
    if not re.fullmatch(r'[0-9a-f]{64}', identity):
        raise ValueError('Invalid cache identity')
    parent = Path(parent)
    if parent.is_symlink():
        raise ValueError('Refusing symlinked cache directory')
    parent.mkdir(parents=True, exist_ok=True)
    path = parent / identity
    marker = path / MARKER
    if path.is_symlink():
        raise ValueError('Refusing symlinked work cache')
    if path.exists():
        if not path.is_dir():
            raise ValueError('Work cache is not a directory')
        try:
            valid = not marker.is_symlink() and marker.is_file() and marker.stat().st_size < 4096 and json.loads(marker.read_text(encoding='utf-8')) == {'identity': identity, 'validated': True}
        except (OSError, ValueError):
            valid = False
        if valid:
            # Remove the success marker before modifying cached state. An interrupted
            # build cannot be mistaken for a validated cache on the next attempt.
            marker.unlink()
            emit('[Cache] Reusing previously validated work directory')
        else:
            old = parent / (identity + '.incomplete-' + uuid.uuid4().hex)
            path.rename(old)
            emit('[Cache] Preserved incomplete work directory: ' + str(old))
    path.mkdir(exist_ok=True)
    return path


def finish_cache(path, identity):
    path = Path(path)
    if path.is_symlink() or path.name != identity or not re.fullmatch(r'[0-9a-f]{64}', identity):
        raise ValueError('Invalid cache location')
    _atomic_json(path / MARKER, {'identity': identity, 'validated': True})


def failure_report(report, exc, stage, started, keys=None):
    report.update(status='failed', error=redact(exc, keys), failure_stage=stage,
                  failure_kind=failure_kind(exc, stage), elapsed_seconds=round(time.monotonic()-started, 2))
    return report
