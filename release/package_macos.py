"""Build an Apple Silicon setup-launcher DMG on a native macOS runner."""
import os
import plistlib
import shutil
import subprocess
import sys
import platform
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ('install_nxfusion.py', 'orion_layout.py', 'nxfusion.png', 'nxfusion.ico',
         'UPSTREAM-LICENSE.txt', 'README.txt', 'Install NXFusion.command', 'Launch NXFusion.command')


def stage(root, stage):
    app = stage / 'NXFusion.app'
    contents = app / 'Contents'
    executable = contents / 'MacOS' / 'NXFusion'
    payload = contents / 'Resources' / 'payload'
    executable.parent.mkdir(parents=True)
    payload.mkdir(parents=True)
    for name in FILES:
        shutil.copyfile(root / 'orion' / name, payload / name)
    for name in ('Install NXFusion.command', 'Launch NXFusion.command'):
        (payload / name).chmod(0o755)
    shutil.copyfile(root / 'release/macos_launcher.sh', executable)
    executable.chmod(0o755)
    info = {'CFBundleName': 'NXFusion', 'CFBundleDisplayName': 'NXFusion Orion',
            'CFBundleIdentifier': 'org.nxfusion.orion.setup', 'CFBundleExecutable': 'NXFusion',
            'CFBundlePackageType': 'APPL', 'CFBundleShortVersionString': '0.37.3',
            'CFBundleVersion': '0.37.3', 'CFBundleIconFile': 'NXFusion.icns',
            'LSArchitecturePriority': ['arm64'], 'NSHighResolutionCapable': True}
    (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
    return app


def run(*args):
    subprocess.run([str(arg) for arg in args], check=True)


def main():
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise RuntimeError('Use a native Apple Silicon macOS runner.')
    import tempfile
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        staging = temp / 'dmg'
        app = stage(ROOT, staging)
        iconset = temp / 'NXFusion.iconset'
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = f'icon_{size}x{size}' + ('@2x' if scale == 2 else '') + '.png'
                run('sips', '-z', size*scale, size*scale, ROOT/'orion/nxfusion.png', '--out', iconset/name)
        run('iconutil', '-c', 'icns', iconset, '-o', app/'Contents/Resources/NXFusion.icns')
        run('bash', '-n', app/'Contents/MacOS/NXFusion')
        run('plutil', '-lint', app/'Contents/Info.plist')
        run('codesign', '--force', '--sign', '-', app)
        run('codesign', '--verify', '--strict', app)
        (staging/'Applications').symlink_to('/Applications')
        output = dist/'NXFusion-Orion-0.37.3-macOS-arm64.dmg'
        run('hdiutil', 'create', '-ov', '-volname', 'NXFusion Orion', '-srcfolder', staging, '-format', 'UDZO', output)
        run('hdiutil', 'verify', output)


if __name__ == '__main__':
    main()
