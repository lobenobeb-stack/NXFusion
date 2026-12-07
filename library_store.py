"""Local-only NXFusion library. No game data or credentials stored; optional artwork cache."""
import json
import os
import plistlib
import re
import tempfile
import zipfile
from game_import import inspect_source, embedded_icon, FORMATS
from pathlib import Path


def data_dir():
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / 'NXFusion'
    import sys
    if sys.platform == 'darwin':
        return Path.home() / 'Library/Application Support/NXFusion'
    return Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'nxfusion'


def read_ipa(path):
    with zipfile.ZipFile(path) as z:
        names = [i for i in z.infolist() if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist', i.filename)]
        if len(names) != 1 or names[0].file_size > 2 * 1024 * 1024:
            raise ValueError('Expected one iOS app Info.plist')
        info = plistlib.loads(z.read(names[0]))
    if not isinstance(info, dict):
        raise ValueError('Invalid app metadata')
    return info


def inspect_package(path, verified=False):
    p = Path(path).expanduser().resolve(strict=True)
    if p.is_file() and p.suffix.lower() == '.ipa':
        info = read_ipa(p)
        kind = 'ipa'
    elif p.is_dir() and p.suffix.lower() == '.app':
        f = p / 'Contents/Info.plist'
        if f.stat().st_size > 2 * 1024 * 1024:
            raise ValueError('App metadata too large')
        info = plistlib.loads(f.read_bytes())
        kind = 'app'
    elif p.is_file() and p.suffix.lower().lstrip('.') in FORMATS:
        return inspect_source(p)
    else:
        raise ValueError('Select a game package, IPA or macOS .app bundle')
    name = str(info.get('CFBundleDisplayName') or info.get('CFBundleName') or p.stem)[:120]
    bundle = str(info.get('CFBundleIdentifier', ''))
    match = re.search(r'(?i)\b((?:0100|0400)[0-9a-f]{12})\b', bundle)
    return dict(path=str(p), name=name, kind=kind, title_id=match[1].upper() if match else '',
                version=str(info.get('CFBundleShortVersionString', ''))[:40], cover='',
                verified=bool(verified), chip='', engine='', added=0)


class Library:
    def __init__(self, root=None):
        self.root = Path(root) if root is not None else data_dir()
        self.file = self.root / 'library.json'
        self.items = []
        self.settings = {}
        if self.file.exists():
            d = json.loads(self.file.read_text(encoding='utf-8'))
            if not isinstance(d, dict) or not isinstance(d.get('items'), list) or not isinstance(d.get('settings'), dict):
                raise ValueError('Invalid library file')
            self.items = [x for x in d['items'] if isinstance(x, dict) and isinstance(x.get('path'), str) and isinstance(x.get('name'), str)]
            self.settings = d['settings']

    def save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix='library-', suffix='.tmp', dir=self.root)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(dict(items=self.items, settings=self.settings), f, indent=2, ensure_ascii=False)
            os.replace(temp, self.file)
        finally:
            if os.path.exists(temp): os.unlink(temp)

    def add(self, path, verified=False, report=None):
        import time
        item = inspect_package(path, verified)
        old = next((i for i in self.items if i['path'] == item['path']), {})
        if not old and item.get('title_id'):
            old = next((i for i in self.items if i.get('title_id') == item['title_id'] and i.get('sgdb_id')), {})
        item['cover'] = old.get('cover') or item['cover']
        for key in ('hero','icon','sgdb_id','cover_source','hero_source','icon_source'):
            if key in old: item[key] = old[key]
        if not item['cover'] and item['kind'] == 'ipa':
            try:
                import hashlib
                art = embedded_icon(path)
                if art:
                    folder = self.root / 'artwork'; folder.mkdir(parents=True, exist_ok=True)
                    icon = folder / (hashlib.sha256(art).hexdigest() + '.png')
                    icon.write_bytes(art); item['cover'] = str(icon)
            except (OSError, ValueError, zipfile.BadZipFile):
                pass
        item['added'] = time.time()
        if report and verified:
            item['chip'] = str(report.get('target_chip_requested', ''))
            item['engine'] = str(report.get('engine', ''))
        self.items = [item] + [i for i in self.items if i['path'] != item['path']]
        self.save()
        return item

    def remove(self, path):
        self.items = [i for i in self.items if i['path'] != path]
        self.save()

    def search(self, text=''):
        q = text.strip().casefold()
        return [i for i in self.items if q in (i['name'] + ' ' + i.get('title_id', '')).casefold()]
