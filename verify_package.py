"""Check a NXFusion source package without downloading games or accessing secrets."""
import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath


def verify(root):
    root = Path(root).resolve()
    required = ('appearance.py', 'appearance_qt.py', 'tests/test_appearance.py', 'tests/test_appearance_qt.py', 'tests/test_recent_mac.py', 'fusion_engine.py', 'tests/test_fusion_engine.py', 'THIRD-PARTY-NOTICES.md', 'local_build.py', 'LOCAL-SETUP.md', 'tests/test_local_build.py', 'mac_build.py', 'tests/test_mac_build.py', 'MAC-SETUP.md', 'artwork.py', 'tests/test_artwork.py', 'studio.py', 'game_import.py', 'requirements-desktop.txt', 'assets/nxfusion.png', '.github/workflows/desktop-release.yml', 'tests/test_game_import.py', 'library_store.py', 'tests/test_library_store.py', 'desktop.py', 'desktop_core.py', 'benchmark.py', 'Start-NXFusion.cmd', 'Start-NXFusion.command', 'tests/test_desktop.py', 'ipa_guard.py', 'backlog.py', 'game-test-backlog.json', 'tests/test_ipa_guard.py', 'tests/test_backlog.py', 'apply.py', 'manifest.json', 'UPSTREAM-LICENSE.txt', '.github/workflows/build.yml', 'README.md', 'compatibility.py', 'tests/test_compatibility.py', 'playtest.py', 'tests/test_playtest.py', 'pc_port.py', 'tests/test_pc_port.py', 'tests/test_switch2.py', 'tests/test_switch_family.py', 'nx18_policy.py', 'tests/test_nx18_policy.py', 'legacy_policy.py', 'tests/test_legacy_policy.py', 'runtime_log.py', 'tests/test_runtime_log.py', '.github/workflows/pc-port.yml', 'examples/pc-port-smoke/CMakeLists.txt', 'examples/pc-port-smoke/main.m', 'examples/pc-port-smoke/motion.c')
    for name in required:
        if not (root / name).is_file():
            raise ValueError(f'Missing required file: {name}')
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    commit, version = manifest['upstream_commit'], manifest['version']
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'\d+\.\d+', version):
        raise ValueError('Invalid source revision or release version')
    # The retained overlay manifest is v0.36, not the current Orion workflow.
    workflow_path = root / 'tests/fixtures/legacy-v036-build.yml'
    if version != '0.36' or not workflow_path.is_file():
        raise ValueError('Legacy manifest workflow reference missing or unsupported')
    workflow = workflow_path.read_text(encoding='utf-8')
    if f'expected={commit} ;;' not in workflow or f'v{version} Native Source Builder' not in workflow:
        raise ValueError('Workflow and manifest revision/version mismatch')
    from nx18_policy import NX18_PIN
    if f'expected={NX18_PIN} ;;' not in workflow:
        raise ValueError('NX18 release pin mismatch')
    from legacy_policy import LEGACY_PIN
    if f'expected={LEGACY_PIN} ;;' not in workflow:
        raise ValueError('Legacy engine pin mismatch')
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
