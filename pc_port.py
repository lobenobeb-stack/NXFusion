"""Build iOS-ready source projects, not Windows PE executables. No game data is supplied."""
import argparse
import json
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


def inside(root, name):
    root = Path(root).resolve()
    rel = Path(name)
    if rel.is_absolute() or '..' in rel.parts or '\\' in name:
        raise ValueError('Use a repository-relative path without ..')
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Path escapes the repository')
    return path


def inspect_source(path):
    if not path.exists():
        raise ValueError('Source path does not exist. Supply your authorized source project.')
    if path.is_file():
        if path.suffix.lower() in {'.exe', '.dll', '.msi'}:
            raise ValueError('Windows binaries are not iOS source projects; PE/Win32 translation is not implemented.')
        raise ValueError('Select a source project directory, .xcodeproj or .xcworkspace.')
    if path.suffix == '.xcodeproj' and (path / 'project.pbxproj').is_file():
        return 'xcode-project'
    if path.suffix == '.xcworkspace' and (path / 'contents.xcworkspacedata').is_file():
        return 'xcode-workspace'
    if (path / 'ProjectSettings/ProjectVersion.txt').is_file() and (path / 'Assets').is_dir():
        return 'unity-source-needs-ios-export'
    if any(path.glob('*.uproject')):
        return 'unreal-source-needs-ios-export'
    if (path / 'project.godot').is_file():
        return 'godot-source-needs-ios-export'
    if (path / 'CMakeLists.txt').is_file():
        return 'cmake-source'
    if any(path.glob('*.exe')) or any(path.glob('*.dll')):
        raise ValueError('Windows binary folder detected; a native iOS source project is required.')
    raise ValueError('No supported source project detected. Select the exact Xcode project or CMake source directory.')


def check_app_name(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._-]{0,99}\.app', name):
        raise ValueError('App name must be a simple .app filename, e.g. MyGame.app')
    return name


def run(args):
    subprocess.run([str(x) for x in args], check=True)


def capture(args):
    return subprocess.check_output([str(x) for x in args], text=True)


def build_source(kind, source, target, work):
    if not target.strip() or target.startswith('-') or '\n' in target or '\r' in target:
        raise ValueError('Supply a valid Xcode scheme or CMake target name.')
    if kind in ('xcode-project', 'xcode-workspace'):
        flag = '-project' if kind == 'xcode-project' else '-workspace'
        run(['xcodebuild', flag, source, '-scheme', target, '-configuration', 'Release',
             '-sdk', 'iphoneos', '-destination', 'generic/platform=iOS', '-derivedDataPath', work,
             'CODE_SIGNING_ALLOWED=NO', 'CODE_SIGNING_REQUIRED=NO', 'build'])
    elif kind == 'cmake-source':
        run(['cmake', '-S', source, '-B', work, '-G', 'Xcode', '-DCMAKE_SYSTEM_NAME=iOS',
             '-DCMAKE_OSX_SYSROOT=iphoneos', '-DCMAKE_OSX_ARCHITECTURES=arm64',
             '-DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED=NO', '-DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_REQUIRED=NO'])
        run(['cmake', '--build', work, '--config', 'Release', '--target', target, '--', 'CODE_SIGNING_ALLOWED=NO', 'CODE_SIGNING_REQUIRED=NO'])
    else:
        raise ValueError(f'{kind}: export an iOS Xcode project using the engine first.')


def select_app(work, name):
    work = Path(work).resolve()
    matches = [p for p in work.rglob(check_app_name(name)) if p.is_dir() and p.resolve().is_relative_to(work)]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one {name} in build products, found {len(matches)}')
    return matches[0]


def app_info(app):
    with (app / 'Info.plist').open('rb') as f:
        info = plistlib.load(f)
    name = info.get('CFBundleExecutable', '')
    if not isinstance(name, str) or not name or Path(name).name != name or name in ('.', '..') or '\\' in name:
        raise ValueError('Invalid app executable name')
    executable = (app / name).resolve()
    if not executable.is_file() or not executable.is_relative_to(app.resolve()):
        raise ValueError('Missing app executable')
    if info.get('CFBundlePackageType') != 'APPL' or not info.get('CFBundleIdentifier'):
        raise ValueError('Expected an iOS application bundle with a bundle identifier')
    if 'iPhoneOS' not in info.get('CFBundleSupportedPlatforms', []):
        raise ValueError('Not a device iOS app (simulator and Mac builds are unsupported)')
    return info, executable


def validate_binary(executable):
    if 'arm64' not in capture(['xcrun', 'lipo', '-archs', executable]).split():
        raise ValueError('Expected an arm64 device executable')
    if not re.search(r'^\s*platform\s+(?:IOS|2)\s*$', capture(['xcrun', 'vtool', '-arch', 'arm64', '-show-build', executable]), re.MULTILINE | re.IGNORECASE):
        raise ValueError('Mach-O does not declare the iOS device platform')


def package(app, out):
    info, exe = app_info(app)
    validate_binary(exe)
    out.mkdir(parents=True, exist_ok=True)
    payload = out / 'Payload'
    payload.mkdir()
    run(['ditto', app, payload / app.name])
    ipa = out / 'NXFusion-PC-Port.ipa'
    run(['ditto', '-c', '-k', '--keepParent', payload, ipa])
    with ZipFile(ipa) as z:
        prefix = f'Payload/{app.name}/'
        if prefix + 'Info.plist' not in z.namelist() or prefix + info['CFBundleExecutable'] not in z.namelist():
            raise ValueError('IPA archive is missing required app files')
        if z.testzip() is not None:
            raise ValueError('IPA archive CRC check failed')
    shutil.rmtree(payload)
    report = {'builder_version': '0.22', 'backend': 'native-ios-source', 'bundle_id': info['CFBundleIdentifier'],
              'result': 'unsigned_ipa_packaged', 'device_playtest': 'not_performed', 'windows_binary_translation': False}
    (out / 'pc-build-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path.cwd())
    p.add_argument('--source', required=True)
    p.add_argument('--target', default='')
    p.add_argument('--app', default='MyGame.app')
    p.add_argument('--work', type=Path)
    p.add_argument('--output', type=Path)
    p.add_argument('--preflight', action='store_true')
    a = p.parse_args()
    try:
        source = inside(a.root, a.source)
        kind = inspect_source(source)
        print(json.dumps({'source_kind': kind, 'native_build_path': kind in ('cmake-source', 'xcode-project', 'xcode-workspace'), 'gameplay_verified': False}))
        if a.preflight:
            return
        if sys.platform != 'darwin':
            raise ValueError('iOS device compilation requires macOS with Xcode.')
        if not a.work or not a.output:
            raise ValueError('--work and --output are required for build')
        check_app_name(a.app)
        if a.work.exists() or a.output.exists():
            raise ValueError('Work and output directories must be new to avoid stale build products.')
        build_source(kind, source, a.target, a.work)
        package(select_app(a.work, a.app), a.output)
    except (OSError, ValueError, subprocess.CalledProcessError, plistlib.InvalidFileException) as exc:
        p.exit(1, f'PC source port failed: {exc}\n')


if __name__ == '__main__':
    main()
