"""Generate recognition data only, independently of executable build backends."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT/'upstream-games'/'compatibility.json'
PRIORITY = [
    ('mk11', 'Mortal Kombat 11', 'Switch', {}),
    ('040091C0232EE000', 'Persona 3 Reload', 'Switch 2', {'v262144':'d6c415c3d1ff71490b10784f46ec5c2a'}),
    ('sm3das', 'Super Mario 3D All-Stars', 'Switch', {}),
    ('smg', 'Super Mario Galaxy', 'Switch', {}),
    ('0100183010F12000', 'Jump Force', 'Switch', {'1.04':'7fc5c47a62eec0ec898bb21b77f97ed3'}),
    ('sonic-crossworlds', 'Sonic Racing: CrossWorlds', 'Switch', {}),
]


def generate():
    rows = []
    def add(key, title, platform, ids, origin):
        rows.append(dict(id=key, title=title, platform=platform, buildPrefixes=ids,
                         source=origin, supportedVersions=[], executable="Inspection only",
                         graphics=[], issues=["No verified mobile runtime for this build."],
                         deviceRequirements=None, recommendedSettings=None, tests=[],
                         performance=[], saveCompatibility="Unknown"))
    for row in PRIORITY:
        add(*row, 'NXFusion diagnostic records')
    pack = ROOT/'mobile'/'profiles'
    source = json.loads((pack/'catalog.json').read_bytes())
    for key, entry in source['profiles'].items():
        data = (pack/(key+'.tsv')).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise ValueError('Unpinned table ' + key)
        ids = {}
        for line in data.decode().splitlines():
            if not line.startswith('build\t'):
                continue
            fields = line.split('\t')
            for item in fields:
                if re.fullmatch(r'main=[0-9a-fA-F]{32}', item):
                    ids[fields[1]] = item[5:].lower()
        add(key, entry['title'], 'Switch 2' if key.startswith('04') else 'Switch', ids,
            source['source']+'@'+source['revision'])
    assert len({r['id'] for r in rows}) == len(rows)
    return dict(schema=1, revision=1, profiles=rows)


if __name__ == '__main__':
    PATH.write_text(json.dumps(generate(), indent=2, ensure_ascii=False)+'\n')
