"""Check a NXFusion source package without downloading games or accessing secrets."""
import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath


def verify(root):
    root = Path(root).resolve()
    required = ('apply.py', 'manifest.json', 'UPSTREAM-LICENSE.txt', '.github/workflows/build.yml', 'README.md', 'compatibility.py', 'tests/test_compatibility.py', 'playtest.py', 'tests/test_playtest.py', 'pc_port.py', 'tests/test_pc_port.py', 'tests/test_switch2.py', 'tests/test_switch_family.py', '.github/workflows/pc-port.yml', 'examples/pc-port-smoke/CMakeLists.txt', 'examples/pc-port-smoke/main.m', 'examples/pc-port-smoke/motion.c')
    for name in required:
        if not (root / name).is_file():
            raise ValueError(f'Missing required file: {name}')
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    commit, version = manifest['upstream_commit'], manifest['version']
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'\d+\.\d+', version):
        raise ValueError('Invalid source revision or release version')
    workflow = (root / '.github/workflows/build.yml').read_text(encoding='utf-8')
    if f'expected={commit} ;;' not in workflow or f'v{version} Native Source Builder' not in workflow:
        raise ValueError('Workflow and manifest revision/version mismatch')
    files = manifest['files']
    if not isinstance(files, dict) or not files:
        raise ValueError('Empty source overlay manifest')
    for name, spec in files.items():
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or str(path) != name:
            raise ValueError(f'Invalid overlay path: {name}')
        src = root / 'overlay' / name
        if not src.is_file() or not src.resolve().is_relative_to(root / 'overlay'):
            raise ValueError(f'Missing or invalid overlay file: {name}')
        if hashlib.sha256(src.read_bytes()).hexdigest() != spec['new']:
            raise ValueError(f'Overlay hash mismatch: {name}')
    actual = {p.relative_to(root / 'overlay').as_posix() for p in (root / 'overlay').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    if actual != set(files):
        raise ValueError('Unexpected files in source overlay: ' + ', '.join(sorted(actual - set(files))))
    for name in ('test_loader.py', 'test_reloc.py', 'test_relr.py', 'test_symcount.c', 'test_jumpforce_probe.c'):
        if not (root / 'tests' / name).is_file():
            raise ValueError(f'Missing regression test: {name}')
    return {'version': version, 'upstream_commit': commit, 'overlay_files_verified': len(files)}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', nargs='?', default=Path(__file__).resolve().parent, type=Path)
    a = p.parse_args()
    try:
        print(json.dumps(verify(a.root), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, f'NXFusion package check failed: {exc}\n')
