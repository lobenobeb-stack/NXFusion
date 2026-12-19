"""Build NXFusion Core plus five self-contained game IPAs with the iOS SDK."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
import struct
import stat
import compatibility

HERE = Path(__file__).resolve().parent
MOBILE, ROOT = HERE.parent, HERE.parents[1]
sys.path[:0] = [str(ROOT), str(MOBILE)]
import backdrops
from fusioncore import board_port, mobile_cache
from fusioncore.mobile_core import source, arcade_source

PROFILES = ROOT / 'upstream-games/switch/profiles.json'
VERSION = '6.2.0'
MINIMUM = '17.0'
BUNDLE_ID = 'org.nxfusion.core'
IOS = ['xcrun', '--sdk', 'iphoneos']


def run(*command):
    subprocess.run(command, check=True)


def assets(base, app, sdk_tool=IOS):
    catalog = base/'Assets.xcassets'

    def add(folder, **spec):
        directory = catalog/folder
        directory.mkdir(exist_ok=True, parents=True)
        (directory/'Contents.json').write_text(json.dumps(
            dict(info=dict(author='xcode', version=1), **spec)))
        return directory

    add('')
    icon = add('AppIcon.appiconset', images=[dict(idiom='universal', platform='ios',
                                                 filename='Icon.png', size='1024x1024')])
    shutil.copyfile(MOBILE/'NXFusion.png', icon/'Icon.png')
    for scene in backdrops.PALETTES:
        folder = add('Fusion'+scene+'.dataset', data=[dict(idiom='universal', filename='scene.bin')])
        (folder/'scene.bin').write_bytes(backdrops.texture(scene))
    partial = base/'icons.plist'
    run(*sdk_tool, 'actool', catalog, '--compile', app, '--platform', sdk_tool[-1],
        '--minimum-deployment-target', MINIMUM, '--target-device', 'iphone',
        '--target-device', 'ipad', '--app-icon', 'AppIcon',
        '--output-partial-info-plist', partial, '--output-format', 'human-readable-text')
    return plistlib.loads(partial.read_bytes())


def compile_app(base, app, port=None, cache=None, *, simulator=False):
    sdk_tool = ['xcrun', '--sdk', 'iphonesimulator'] if simulator else IOS
    sdk = subprocess.check_output([*sdk_tool, '--show-sdk-path'], text=True).strip()
    target = ['-target', 'arm64-apple-ios'+MINIMUM+('-simulator' if simulator else '')]
    bridge = base/'Bridge.h'
    bridge.write_text('#include "NXFusionCore.h"\n#include "FusionMobileCore.h"\n#include "TextureProbe.h"\n')
    guest, arcade = base/'Guest.cpp', base/'Arcade.cpp'
    guest.write_text(source())
    arcade.write_text(port if port is not None else arcade_source())
    objects = []
    inputs = [guest, arcade, MOBILE/'FusionMobileCore.cpp', ROOT/'native/runtime_texture.cpp',
              HERE/'TextureProbe.mm', ROOT/'native/metal_cache091.mm', ROOT/'native/runtime_metal.mm']
    if cache:
        mobile_cache.private_dir(cache)
        compiler = subprocess.check_output([*sdk_tool, 'clang++', '--version'], text=True)
        compiler += subprocess.check_output([*sdk_tool, '--show-sdk-build-version'], text=True)
        headers = sorted(p for folder in (MOBILE, HERE, ROOT/'native') for p in folder.glob("*.h*")
                         if p.suffix in (".h",".hpp"))
    for cpp in inputs:
        obj = base/(cpp.stem+'.o')
        command = [*sdk_tool, 'clang++', *target, '-std=c++17', '-O2', '-isysroot', sdk,
                   '-I', MOBILE, '-I', ROOT/'native']
        if cpp.suffix == '.mm':
            command += ['-fobjc-arc', '-fblocks']
        key = mobile_cache.object_key(compiler, command, [cpp, *headers]) if cache else None
        if cache and mobile_cache.restore(cache, key, obj):
            print("Reused", cpp.name, flush=True)
        else:
            print("Compiling", cpp.name, flush=True)
            run(*command, '-c', cpp, '-o', obj)
            if cache:
                mobile_cache.persist(cache, key, obj)
        objects.append(obj)
    shutil.copyfile(HERE/'Probe.metal', app/'Probe.metal')
    # The GPU compiles the bundled shader through the cache at first use.
    # Check its syntax offline too when the Metal toolchain is installed.
    if subprocess.run([*sdk_tool, 'metal', '--version'], capture_output=True).returncode == 0:
        run(*sdk_tool, 'metal', '-c', HERE/'Probe.metal', '-o', base/'Probe.air')
    swift = [MOBILE/name for name in ('NXFusionIdentity.swift','FusionArcade.swift','FusionArcadeView.swift')]
    swift.extend(sorted(HERE.glob('*.swift')))
    run(*sdk_tool, 'swiftc', '-module-name', 'NXFusion', '-swift-version', '5',
        '-D', 'FUSION_STANDALONE', '-parse-as-library', '-O', '-whole-module-optimization',
        *target, '-sdk', sdk, '-import-objc-header', bridge, '-Xcc', '-I'+str(MOBILE), '-Xcc', '-I'+str(HERE), '-framework', 'Metal',
        *swift, *objects, '-lc++', '-o', app/'NXFusion')
    linked = subprocess.check_output(['xcrun','otool','-L', app/'NXFusion'], text=True)
    if any(name in linked.lower() for name in ('ibuilder','hypercore','nxnative')):
        raise ValueError('External engine dependency')
    symbols = subprocess.check_output(['xcrun','nm',app/'NXFusion'], text=True)
    for name in ('nxfusion_arcade_start','nxfusion_arcade_move','nxfusion_background','nxfusion_core_check'):
        if ' T _'+name not in symbols:
            raise ValueError('Missing core function '+name)
    run('xcrun','lipo',app/'NXFusion','-verify_arch','arm64')
    run('xcrun','strip','-x', app/'NXFusion')


def metadata(icon, game):
    rotations = ['UIInterfaceOrientation'+item for item in
                 ('Portrait','LandscapeLeft','LandscapeRight')]
    info = dict(icon, CFBundleDevelopmentRegion='en', CFBundleExecutable='NXFusion',
                CFBundleDisplayName='NXFusion Mobile', CFBundleName='NXFusion',
                CFBundleIdentifier=BUNDLE_ID, CFBundleInfoDictionaryVersion='6.0',
                CFBundlePackageType='APPL', CFBundleShortVersionString=VERSION,
                CFBundleVersion='620', MinimumOSVersion=MINIMUM, LSRequiresIPhoneOS=True,
                UIDeviceFamily=[1,2], UILaunchScreen={}, CFBundleSupportedPlatforms=['iPhoneOS'],
                UIRequiredDeviceCapabilities=['arm64'], UISupportedInterfaceOrientations=rotations,
                NXFusionCore='NXFusion A64', UIUserInterfaceStyle='Dark')
    info['UISupportedInterfaceOrientations~ipad'] = rotations+['UIInterfaceOrientationPortraitUpsideDown']
    if game:
        info.update(NXFusionLaunchID=game['id'], CFBundleIdentifier=BUNDLE_ID+'.'+game['id'],
                    CFBundleDisplayName='NXFusion · '+game['name'])
    return info


def package(app, info, destination):
    (app/'Info.plist').write_bytes(plistlib.dumps(info,fmt=plistlib.FMT_BINARY))
    run('codesign','--force','--sign','-','--timestamp=none',app)
    run('codesign','--verify','--strict',app)
    entitlements = subprocess.check_output(['codesign','-d','--entitlements','-',app])
    if entitlements and plistlib.loads(entitlements):
        raise ValueError('Unexpected entitlement in the ad hoc app')
    with zipfile.ZipFile(destination,'w', zipfile.ZIP_DEFLATED, compresslevel=9) as ipa:
        for path in sorted(app.rglob('*')):
            if path.is_file():
                ipa.write(path, Path('Payload')/app.name/path.relative_to(app))
    with zipfile.ZipFile(destination) as check:
        prefix = 'Payload/'+app.name+'/'
        if check.testzip() or len(set(check.namelist())) != len(check.infolist()):
            raise ValueError('Archive integrity failure')
        if any(not i.filename.startswith(prefix) or stat.S_ISLNK(i.external_attr >> 16) or
               '..' in i.filename.split('/') or i.filename.endswith(('.mobileprovision','.p12','.p8'))
               for i in check.infolist()):
            raise ValueError('Unexpected package entry')
        if plistlib.loads(check.read(prefix+'Info.plist')) != info:
            raise ValueError('Metadata mismatch')
        with check.open(prefix+'NXFusion') as binary:
            magic, cpu, _, kind = struct.unpack('<4I', binary.read(16))
        if (magic,cpu,kind) != (0xfeedfacf,0x0100000c,2):
            raise ValueError('Expected arm64 device executable')
    print(destination.name, destination.stat().st_size, info['CFBundleIdentifier'], flush=True)


def build(base, out, board=None, cache=None):
    out.mkdir(exist_ok=True, parents=True)
    template = base/'template'
    template.mkdir()
    spec = None
    if board:
        spec = board_port.read_spec(board)
        program, key = board_port.program(spec)
        print("Checking all 1,048,576 board and tap combinations", flush=True)
        board_port.validate(program)
    compile_app(base, template, program if spec else None, cache)
    icons = assets(base,template)
    shutil.copyfile(ROOT/'LICENSE', template/'NXFusion-LICENSE.txt')
    if spec:
        app = base/'NXFusion.app'
        shutil.copytree(template, app)
        info = metadata(icons, None)
        info.update(NXFusionPort=key, NXFusionRules=spec['instructions'],
                    CFBundleDisplayName=spec['name'], CFBundleIdentifier='org.nxfusion.port.'+spec['slug'])
        result = out/(spec['slug']+'.ipa')
        package(app, info, result)
        (out/(result.name+'.sha256')).write_text(hashlib.sha256(result.read_bytes()).hexdigest()+'  '+result.name+'\n')
        return
    games = [row for row in json.loads(PROFILES.read_bytes())['profiles'] if row['category']=='games']
    if len(games) != 5 or any(g['route']!='shared-source' or g['core']!='nxfusion'
                              or g['id']!=g['name'].lower().replace(' ','-') for g in games):
        raise ValueError('Invalid export list')
    master = base/'NXFusion.app'
    shutil.copytree(template, master)
    shutil.copyfile(PROFILES,master/'profiles.json')
    if compatibility.generate() != json.loads(compatibility.PATH.read_bytes()):
        raise ValueError('Regenerate the compatibility catalog')
    shutil.copyfile(compatibility.PATH, master/'compatibility.json')
    shutil.copyfile(MOBILE/'profiles/nxnative-LICENSE.txt', master/'nxnative-LICENSE.txt')
    exports = master/'Exports'
    exports.mkdir()
    for game in games:
        with tempfile.TemporaryDirectory(dir=base) as folder:
            app = Path(folder)/'NXFusion.app'
            shutil.copytree(template,app)
            package(app, metadata(icons,game), exports/('NXFusion-'+game['id']+'.ipa'))
    result = out/'NXFusion-Mobile.ipa'
    package(master,metadata(icons,None),result)
    digest = hashlib.sha256(result.read_bytes()).hexdigest()
    (out/(result.name+'.sha256')).write_text(digest+'  '+result.name+'\n')
    shutil.copyfile(ROOT/'LICENSE', out/'NXFusion-LICENSE.txt')
    report = dict(commit=subprocess.check_output(['git','-C',ROOT,'rev-parse','HEAD'],text=True).strip(),
                  xcode=subprocess.check_output(['xcodebuild','-version'],text=True).strip(),
                  version=VERSION, identifier=BUNDLE_ID, signature='ad hoc', sha256=digest,
                  architecture='arm64', deviceTests='pending',
                  exports={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(exports.glob('*.ipa'))})
    (out/'build-info.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--board', type=Path, help='Compile a standalone original A64 toggle puzzle')
    parser.add_argument('--cache', type=Path, help='Optional private local object cache directory')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        build(Path(temp),args.out.resolve(),args.board,args.cache)
