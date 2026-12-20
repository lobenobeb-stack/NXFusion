"""Generate a reproducible, metadata-only iOS catalog. Normal builds are offline."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fusioncore.independent_catalog import catalog

PATH = ROOT/'upstream-games'/'compatibility.json'
SNAPSHOT = PATH.with_name('recognition.json')
REVISION = 'f1cc3fddc2e9ead5bb4ae9455068f0da9cf9ab4a'
SHA256 = '367445b9d9871d8e298f14c0eec48054794728ad6be900a305d2b5554b07f11b'


def snapshot(profiles):
    return (json.dumps(profiles, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()


def generate(data=None):
    data = SNAPSHOT.read_bytes() if data is None else data
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Metadata does not match the reviewed snapshot")
    rows = []
    for key, (name, versions) in json.loads(data).items():
        if not catalog.TITLE.fullmatch(key) or not name.strip() or not versions:
            raise ValueError(key)
        if any(not catalog.VERSION.fullmatch(v) or not catalog.BID.fullmatch(b)
               or int(b, 16) == 0 for v,b in versions.items()):
            raise ValueError('Malformed build prefix for '+key)
        origin = catalog.REPO+'@'+REVISION
        if key == '0100183010F12000':
            versions['1.04'] = '7fc5c47a62eec0ec898bb21b77f97ed3'
            origin += ' + NXFusion diagnostic record 1.04'
        rows.append(dict(id=key, title=name, platform='Switch 2' if key.startswith('04') else 'Switch',
                         buildPrefixes=versions, source=origin, supportedVersions=[],
                         executable="Inspection only", graphics=[],
                         issues=["No verified mobile runtime for this build."],
                         deviceRequirements=None, recommendedSettings=None, tests=[],
                         performance=[], saveCompatibility="Unknown"))
    rows.sort(key=lambda r: (r['title'].casefold(), r['id']))
    return dict(schema=1, revision=2, profiles=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Refetch the pinned public metadata')
    if parser.parse_args().refresh:
        records = catalog.sync(REVISION, all_builds=True)
        catalog.validate(records)
        data = snapshot({row['title_id']: [row['name'], {v: b['modules']['main'] for v,b in row['builds'].items()}]
                         for row in records})
        generate(data)
        SNAPSHOT.write_bytes(data)
    PATH.write_text(json.dumps(generate(), indent=2, ensure_ascii=False)+'\n')
