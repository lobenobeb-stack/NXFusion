"""Exercise the exact NVN source transformation without changing a developer's checkout."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from fusioncore.nvn_gpu_patch import REL, install, transform
from fusioncore.renderer_audit import PIN, audit


def compile_apple_renderer(tree, directory):
    from ci.apple_graphics089 import TARGETS
    # Compile the actual patched translation unit with its upstream generated
    # configuration. This only needs profile metadata from the pinned tree.
    subprocess.run([sys.executable, tree / 'dm/games/game.py', 'header',
                    '0100000000010000', directory / 'game_profile.h'], check=True, timeout=60)
    for sdk, triple in TARGETS.items():
        cmd = ['xcrun', '--sdk', sdk]
        root = subprocess.check_output([*cmd, '--show-sdk-path'], text=True, timeout=60).strip()
        subprocess.run([*cmd, 'clang', '-target', triple, '-isysroot', root, '-fobjc-arc', '-fblocks',
                        '-I', tree / 'dm/gfx/nvn/include', '-I', directory,
                        '-c', tree / REL, '-o', directory / (sdk + '-nvn.o')], check=True, timeout=600)
        print(f'Compiled patched nvn_mtl.m for {triple}.')


def validate(root, apple_sdk=False):
    if subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip() != PIN:
        raise ValueError('Unexpected NVN renderer revision')
    if audit(root)['status'] != 'reviewed_source_present':
        raise ValueError('Unverified renderer or BC reference source')
    with tempfile.TemporaryDirectory() as work:
        tree = Path(work) / 'renderer'
        subprocess.run(['git', 'clone', '--quiet', '--shared', '--no-checkout', root, tree], check=True)
        subprocess.run(['git', '-C', tree, '-c', 'core.autocrlf=false', 'checkout', '--detach', PIN], check=True)
        file = tree / REL
        original = file.read_bytes()
        install(tree)
        install(tree)  # Exact reinstallation must be idempotent.
        if file.read_bytes() != transform(original) or audit(tree)['status'] != 'reviewed_gpu_hook_present':
            raise ValueError('Patched NVN source failed audit')
        if apple_sdk:
            compile_apple_renderer(tree, Path(work))
        install(tree, remove=True)
        if file.read_bytes() != original or audit(tree)['status'] != 'reviewed_source_present':
            raise ValueError('NVN restore did not reproduce the reviewed renderer')
    print('Verified the pinned NVN install, audit, reinstall and byte-exact restore.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('renderer', type=Path)
    parser.add_argument('--apple-sdk', action='store_true', help='Compile the patched renderer with Xcode')
    args = parser.parse_args()
    validate(args.renderer.resolve(strict=True), args.apple_sdk)
