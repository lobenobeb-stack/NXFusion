"""Launch independent simulator builds in a disposable simulator on an Apple silicon Mac."""
import argparse
import hashlib
import json
import platform
import plistlib
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import build

SIM = ['xcrun', 'simctl']


def read(*args):
    return subprocess.check_output(args, text=True, timeout=120).strip()


def run(*args):
    subprocess.run(args, check=True, timeout=240)


def choose():
    devices = json.loads(read(*SIM, 'list', 'devices', 'available', '-j'))['devices']
    options = [(tuple(map(int, runtime.split('.iOS-')[1].split('-'))), d['name'], runtime,
                d['deviceTypeIdentifier']) for runtime, rows in devices.items() if '.iOS-' in runtime
               for d in rows if d['name'].startswith('iPhone ') and d.get('isAvailable')]
    if not options:
        raise RuntimeError('Install an iPhone Simulator runtime first')
    return max(options, key=lambda row: (row[0], row[1].endswith(' Pro'), row[1]))


def launch(udid, template, info, label, output):
    info['CFBundleSupportedPlatforms'] = ['iPhoneSimulator']
    info.pop('UIRequiredDeviceCapabilities', None)
    with tempfile.TemporaryDirectory() as folder:
        app = Path(folder)/'NXFusion.app'
        shutil.copytree(template, app)
        (app/'Info.plist').write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        run('codesign', '--force', '--sign', '-', '--timestamp=none', app)
        bundle = info['CFBundleIdentifier']
        run(*SIM, 'install', udid, app)
        started = read(*SIM, 'launch', udid, bundle)
        if not started.startswith(bundle + ': ') or not started.split()[-1].isdigit():
            raise RuntimeError('Launch failed for ' + bundle)
        screenshot = output/(label+'.png')
        for attempt in range(1, 11):
            time.sleep(5)
            run(*SIM, 'io', udid, 'screenshot', screenshot)
            state = subprocess.run([template.parent/'check-frame', screenshot, label], timeout=15)
            if state.returncode == 0:
                break
            if state.returncode != 1:
                raise RuntimeError('Cannot read the captured image')
        else:
            raise RuntimeError('No visible interface for ' + bundle)
        # Termination fails if the app already crashed or quit.
        run(*SIM, 'terminate', udid, bundle)
        print('Launched, captured and terminated', bundle, flush=True)
        return dict(bundle=bundle, screenshot=label+'.png', captures=attempt)


def smoke(base, out, udid, device, echo_only):
    run(*SIM, 'boot', udid)
    run('xcrun', '--sdk', 'macosx', 'swiftc', build.MOBILE/'tests/CheckFrame.swift',
        '-o', base/'check-frame')
    template = base/'template'
    template.mkdir()
    build.compile_app(base, template, cache=base/'cache', simulator=True)
    icons = build.assets(base, template, ['xcrun','--sdk','iphonesimulator'])
    games = [row for row in json.loads(build.PROFILES.read_bytes())['profiles'] if row['category']=='games']
    library = base/'library'
    shutil.copytree(template, library)
    shutil.copyfile(build.PROFILES, library/'profiles.json')
    shutil.copyfile(build.compatibility.PATH, library/'compatibility.json')
    if device:
        with zipfile.ZipFile(device) as archive:
            (library/'Exports').mkdir()
            for game in games:
                name = 'NXFusion-'+game['id']+'.ipa'
                (library/'Exports'/name).write_bytes(archive.read('Payload/NXFusion.app/Exports/'+name))
    run(*SIM, 'bootstatus', udid, '-b')
    if echo_only:
        game = next(g for g in games if g['id'] == 'echo-pairs')
        return [launch(udid, template, build.metadata(icons, game), game['id'], out)]
    results = [launch(udid, library, build.metadata(icons, None), 'library', out)]
    for game in games:
        results.append(launch(udid, template, build.metadata(icons, game), game['id'], out))
    spec = build.board_port.read_spec(build.HERE/'ring-lights.json')
    port, key = build.board_port.program(spec)
    build.board_port.validate(port)
    other = base/'other'
    other.mkdir()
    shutil.copy2(base/'check-frame', other/'check-frame')
    standalone = other/'template'
    standalone.mkdir()
    build.compile_app(other, standalone, port, cache=base/'cache', simulator=True)
    icon = build.assets(other, standalone, ['xcrun','--sdk','iphonesimulator'])
    info = build.metadata(icon, None)
    info.update(NXFusionPort=key, NXFusionRules=spec['instructions'], CFBundleDisplayName=spec['name'],
                CFBundleIdentifier='org.nxfusion.port.'+spec['slug'])
    results.append(launch(udid, standalone, info, spec['slug'], out))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--device', type=Path, help='Trusted device IPA for library export resources')
    parser.add_argument('--echo-only', action='store_true', help='Test the previously blank Echo Pairs launch')
    args = parser.parse_args()
    if platform.machine() != 'arm64':
        raise RuntimeError('Use an Apple silicon Mac')
    args.out.mkdir(exist_ok=False, parents=True)
    version, name, runtime, model = choose()
    print('Testing', name, version, flush=True)
    udid = read(*SIM, 'create', 'NXFusion-Smoke', model, runtime)
    try:
        with tempfile.TemporaryDirectory() as temp:
            results = smoke(Path(temp), args.out, udid, args.device, args.echo_only)
        report = dict(commit=read('git','rev-parse','HEAD'), simulator=name, runtime=runtime,
                      xcode=read('xcodebuild','-version'), launches=results,
                      exportsFrom=hashlib.sha256(args.device.read_bytes()).hexdigest() if args.device else None)
        (args.out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    finally:
        run(*SIM, 'delete', udid)


if __name__ == '__main__':
    main()
