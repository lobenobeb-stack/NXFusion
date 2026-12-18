"""Load the reviewed outputs of ibuilder-profile upstream-import. Only game.tsv is shipped."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

PACK = Path(__file__).resolve().parent / 'profiles'


def checked_tables(pins, directory=PACK):
    manifest = json.loads((directory / 'catalog.json').read_bytes())
    if (manifest['source'] != 'seedds/nxnative' or
            manifest['revision'] != pins['reviewed_latest_nxnative']):
        raise ValueError('Unexpected upstream profile revision')
    entries = manifest['profiles']
    if not entries or set(entries) != {p.stem for p in directory.glob('*.tsv')}:
        raise ValueError('Profile file list mismatch')
    tables = {}
    for tid, record in entries.items():
        if not re.fullmatch(r'0[14][0-9A-F]{14}', tid):
            raise ValueError('Invalid profile title ID')
        file = directory / (tid + '.tsv')
        if file.is_symlink() or file.stat().st_size > 512 * 1024:
            raise ValueError('Invalid profile file ' + tid)
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != record['sha256']:
            raise ValueError('Profile checksum mismatch ' + tid)
        lines = data.decode('utf-8').splitlines()
        for key, value in [('title_id', tid), ('name', record['title'])]:
            if [line for line in lines if line.startswith(key+'\t')] != [key+'\t'+value]:
                raise ValueError('Profile identity mismatch ' + tid)
        tables[tid] = data
    return tables


def overlay(root, pins):
    tables = checked_tables(pins)
    updates = {}
    for tid, data in tables.items():
        folder = 'app/game-tables/' + tid + '/'
        if (root / folder).exists():
            raise ValueError('Refusing to replace an existing profile ' + tid)
        updates[folder+'game.tsv'] = data
        updates[folder+'upstream.txt'] = (
            'source\tseedds/nxnative@' + pins['reviewed_latest_nxnative'] + '\n'
            'file\tgame.tsv\t' + str(len(data)) + '\t' +
            hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()+'\n'
        ).encode()
    return updates, sorted(tables)


def verify_bundle(app, pins):
    games = app / 'dm/games'
    tables = checked_tables(pins)
    for tid, data in tables.items():
        if (games / tid / 'game.tsv').read_bytes() != data:
            raise ValueError('Bundled profile mismatch ' + tid)
    counts = Counter(p.parent.name[:2] for p in games.glob('*/game.tsv') if p.is_file())
    expected = Counter(pins['base_profile_counts'])
    expected.update(tid[:2] for tid in tables)
    if counts != expected:
        raise ValueError(f'Bundled profile counts {counts} differ from {expected}')
    return dict(counts)
