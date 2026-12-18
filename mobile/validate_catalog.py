"""Check the actual bundled tables and the host/translator identity before publishing."""
import argparse
import json
from pathlib import Path
import plistlib
import subprocess

from audit_engine import audit
from prepare import PINS
from profile_pack import checked_tables, verify_bundle


def verify(app, info, build):
    tables = checked_tables(PINS)
    if info.get('CFBundleShortVersionString') != PINS['mobile_version']:
        raise ValueError('Wrong mobile version')
    if info.get('NXFusionNewProfiles') != sorted(tables):
        raise ValueError('New profile index does not match the reviewed titles')
    if (not build.get('framework_id') or build['framework_id'] == 'dev' or
            any(build.get(k) != PINS['mobile_chain'] for k in ('shader_chain', 'rust_shader_chain'))):
        raise ValueError('Missing engine ID or mismatched shader components')
    counts = verify_bundle(app, PINS)
    report = audit(app, build['shader_chain'])
    report.update(version=info['CFBundleShortVersionString'], framework_id=build['framework_id'],
                  switch_1=counts['01'], switch_2=counts['04'],
                  new_profiles=len(tables), profile_source=PINS['reviewed_latest_nxnative'])
    return report


def check_with_rust(root):
    engine = root / 'target/engine-inputs/engine'
    paths = []
    for tid, expected in checked_tables(PINS).items():
        directory = root / 'app/game-tables' / tid
        if (engine/'dm/games'/tid/'game.tsv').exists():
            raise ValueError('Upstream has already registered ' + tid)
        if (directory/'game.tsv').read_bytes() != expected:
            raise ValueError('Staged profile differs from reviewed table ' + tid)
        paths.append(str(directory))
    subprocess.run(['cargo', 'run', '--locked', '-p', 'ibuilder-profile', '--bin',
                    'ibuilder-profile', '--', 'upstream-check', *paths, '--bundle', str(engine)],
                   cwd=root, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--rust', action='store_true', help='Validate prepared sources with the Rust profile renderer')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.path.resolve()
    if args.rust:
        check_with_rust(root)
    else:
        report = verify(root, plistlib.loads((root/'Info.plist').read_bytes()),
                        plistlib.loads((root/'HyperBuild.plist').read_bytes()))
        output = json.dumps(report, indent=2) + '\n'
        print(output)
        if args.out:
            args.out.write_text(output, encoding='utf-8')
