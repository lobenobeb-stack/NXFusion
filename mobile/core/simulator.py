"""Launch independent simulator builds in a disposable simulator on an Apple silicon Mac."""
import argparse
import json
import platform
import plistlib
import shutil
import subprocess
import tempfile
import time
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


def capture(udid, app, out):
    run(*SIM, 'install', udid, app)
    for index, label in enumerate(['Library','Profiles','Core']):
        bundle = build.BUNDLE_ID
        started = read(*SIM, 'launch', udid, bundle, '--screen', str(index))
        if not started.startswith(bundle + ': '):
            raise RuntimeError('Launch failed for '+label)
        time.sleep(8)
        run(*SIM, 'io', udid, 'screenshot', out/(label+'.png'))
        run(*SIM, 'terminate', udid, bundle)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    out = parser.parse_args().out
    if platform.machine() != 'arm64':
        raise RuntimeError('Use an Apple silicon Mac')
    out.mkdir(parents=True)
    version, name, runtime, model = choose()
    udid = read(*SIM, 'create', 'NXFusion-Smoke', model, runtime)
    try:
        run(*SIM, 'boot', udid)
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            app = base/'NXFusion.app'
            app.mkdir()
            build.compile_app(base, app, simulator=True)
            icon = build.assets(base, app, ['xcrun','--sdk','iphonesimulator'])
            info = build.metadata(icon)
            info['CFBundleSupportedPlatforms'] = ['iPhoneSimulator']
            info.pop('UIRequiredDeviceCapabilities', None)
            (app/'Info.plist').write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            shutil.copyfile(build.compatibility.PATH, app/'compatibility.json')
            shutil.copyfile(build.ROOT/'LICENSE', app/'NXFusion-LICENSE.txt')
            shutil.copyfile(build.MOBILE/'profiles/nxnative-LICENSE.txt', app/'nxnative-LICENSE.txt')
            run('codesign', '--force', '--sign', '-', '--timestamp=none', app)
            capture(udid, app, out)
            # Exercise each player entry point with the same launch key as the exporter.
            profiles = json.loads((app/'ports.json').read_bytes())['profiles']
            for profile in profiles:
                if profile['category'] != 'games' or profile['route'] != 'shared-source':
                    continue
                key = profile['id']
                bundle = 'org.nxfusion.game.' + key
                info.update(CFBundleIdentifier=bundle, NXFusionLaunchID=key,
                            CFBundleDisplayName=profile['name'])
                (app/'Info.plist').write_bytes(plistlib.dumps(info))
                run('codesign', '--force', '--sign', '-', '--timestamp=none', app)
                run(*SIM, 'install', udid, app)
                run(*SIM, 'launch', udid, bundle)
                time.sleep(4)
                run(*SIM, 'io', udid, 'screenshot', out/(key+'.png'))
                run(*SIM, 'terminate', udid, bundle)
        report = dict(commit=read('git','rev-parse','HEAD'), simulator=name, runtime=runtime,
                      xcode=read('xcodebuild','-version'))
        (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    finally:
        run(*SIM, 'delete', udid)
