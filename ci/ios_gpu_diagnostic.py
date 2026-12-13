"""Build the existing synthetic Metal upload fixtures into an original iOS test IPA."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'FusionGPU'
SOURCES = ('ios_gpu_diagnostic.mm', 'metal_upload_test.mm', 'runtime_metal.mm',
           'runtime_texture.cpp', 'metal_cache091.mm', 'metal_cached_texture092.mm')


def pack(app, destination, commit):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('Expected full source commit')
    info = {'CFBundleExecutable': NAME, 'CFBundleIdentifier': 'org.nxfusion.gputest',
            'CFBundleName': 'Fusion GPU Test', 'CFBundleDisplayName': 'Fusion GPU Test',
            'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'CFBundleShortVersionString': '1.0',
            'CFBundleSupportedPlatforms': ['iPhoneOS'], 'MinimumOSVersion': '26.0',
            'UIDeviceFamily': [1, 2], 'UILaunchScreen': {}, 'LSRequiresIPhoneOS': True,
            'UIFileSharingEnabled': True, 'LSSupportsOpeningDocumentsInPlace': True,
            'FusionSourceCommit': commit, 'FusionStreamSamples': 120}
    (app / 'Info.plist').write_bytes(plistlib.dumps(info))
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name in (NAME, 'Info.plist', 'astc_fast.metal'):
            p = app / name
            if not p.is_file() or p.is_symlink() or not p.stat().st_size:
                raise ValueError('Missing diagnostic file: ' + name)
            entry = zipfile.ZipInfo(f'Payload/{NAME}.app/{name}')
            entry.create_system = 3
            entry.external_attr = (0o100755 if name == NAME else 0o100644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, p.read_bytes())
    with zipfile.ZipFile(destination) as z:
        if z.testzip(): raise ValueError('ZIP CRC failed')


def run(args):
    print('+', subprocess.list2cmdline([str(x) for x in args]), flush=True)
    subprocess.run([str(x) for x in args], check=True, timeout=600)


def build(out):
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise RuntimeError('Apple Silicon macOS with Xcode 27.2 required')
    if subprocess.check_output(['xcodebuild','-version'],text=True).splitlines()[0] != 'Xcode 27.2':
        raise RuntimeError('Expected Xcode 27.2')
    commit = subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    if subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain','--untracked-files=no'],text=True).strip():
        raise RuntimeError('Commit source changes before building evidence')
    sdk = subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    clang = ['xcrun','--sdk','iphoneos','clang++','-target','arm64-apple-ios26.0','-isysroot',sdk,'-std=c++17','-O2']
    out = Path(out).resolve(); out.mkdir(parents=True,exist_ok=True)
    if any((out/n).exists() for n in ('FusionGPU.ipa','build-report.json')):
        raise FileExistsError('Choose a new output directory')
    with tempfile.TemporaryDirectory(prefix='fusion-gpu-') as temp:
        temp=Path(temp);app=temp/(NAME+'.app');app.mkdir();objects=[]
        for name in SOURCES:
            source=ROOT/'native'/name; obj=temp/(name+'.o');flags=[]
            if name.endswith('.mm'):flags.extend(['-fobjc-arc','-fblocks'])
            if name=='metal_upload_test.mm':flags.append('-Dmain=fusion_device_fixture')
            run([*clang,*flags,'-c',source,'-o',obj]);objects.append(obj)
        run([*clang,*objects,'-framework','UIKit','-framework','Foundation','-framework','Metal','-o',app/NAME])
        shutil.copyfile(ROOT/'native/astc_fast.metal',app/'astc_fast.metal')
        ipa=temp/'FusionGPU.ipa';pack(app,ipa,commit)
        from fusioncore.build import validate_ipa
        record=validate_ipa(ipa)
        if record['bundle_id']!='org.nxfusion.gputest':raise ValueError('Unexpected bundle')
        shutil.copyfile(ipa,out/'FusionGPU.ipa')
        report={'schema':1,'commit':commit,'ipa':record,'sdk_link_passed':True,'gpu_execution_verified':False,'commercial_gameplay_verified':False,'signed_for_install':False,'fixture_sha256':hashlib.sha256((ROOT/'native/metal_upload_test.mm').read_bytes()).hexdigest()}
        (out/'build-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Original diagnostic IPA built; device execution requires authorized signing and installation.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',default='dist/ios-gpu');build(p.parse_args().out)
