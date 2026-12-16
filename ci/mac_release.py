"""Assemble the NXFusion Mac bundle; compile and verify the actual DMG on Apple Silicon."""
import argparse, json, os, platform, plistlib, shutil, subprocess, sys, tempfile
from pathlib import Path
from ci.package_release import ROOT, source_files

VERSION='0.79'

def assemble(app,executable,root=ROOT,universal=False):
    app=Path(app);root=Path(root);contents=app/'Contents';payload=contents/'Resources/Studio';mac=contents/'MacOS';mac.mkdir(parents=True)
    dest=mac/'NXFusion';shutil.copy2(executable,dest);dest.chmod(0o755)
    for source in source_files(root):
        rel=source.relative_to(root)
        if rel.parts[0] in ('.github','tests','windows-launcher','mac-launcher') or rel.name=='NXFusion.exe':continue
        target=payload/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    if not (payload/'bootstrap.py').is_file() or not (payload/'fusioncore/mac077.py').is_file():raise RuntimeError('Incomplete Studio payload')
    plist={'CFBundleName':'NXFusion','CFBundleDisplayName':'NXFusion Studio','CFBundleIdentifier':'org.nxfusion.studio','CFBundleExecutable':'NXFusion','CFBundlePackageType':'APPL','CFBundleVersion':'79','CFBundleShortVersionString':VERSION,'LSMinimumSystemVersion':'26.6','LSArchitecturePriority':['arm64','x86_64'] if universal else ['arm64'],'NSHighResolutionCapable':True,'LSUIElement':True}
    (contents/'Info.plist').write_bytes(plistlib.dumps(plist))
    return app

def run(*args):subprocess.run([str(a) for a in args],check=True)

def create_verified_dmg(stage, dest):
    """Publish a complete verified image without replacing an existing build."""
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        pending = Path(tmp)/dest.name
        run('hdiutil','create','-volname','NXFusion Studio','-srcfolder',stage,'-format','UDZO',pending)
        if not pending.is_file() or not pending.stat().st_size:
            raise RuntimeError('Empty Studio DMG')
        run('hdiutil','verify',pending)
        os.link(pending, dest)
    return dest


def build(out, universal=False):
    if sys.platform!='darwin' or platform.machine()!='arm64':raise RuntimeError('DMG packaging requires Apple Silicon macOS')
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nxfusion-dmg-') as temp:
        work=Path(temp);bin=work/'launcher';stage=work/'stage';stage.mkdir()
        run('xcrun','--sdk','macosx','swiftc','-target','arm64-apple-macos26.6','-O',ROOT/'mac-launcher/main.swift','-framework','AppKit','-o',bin)
        if universal:
            intel = work/'launcher-intel'
            run('xcrun','--sdk','macosx','swiftc','-target','x86_64-apple-macos26.6','-O',
                ROOT/'mac-launcher/main.swift','-framework','AppKit','-o',intel)
            combined = work/'launcher-universal'
            run('xcrun','lipo','-create',bin,intel,'-output',combined)
            run('xcrun','lipo',combined,'-verify_arch','arm64','x86_64')
            bin = combined
        app=assemble(stage/'NXFusion.app',bin,universal=universal)
        # Convert the existing NXFusion artwork into a native Finder/Dock icon.
        icons=work/'NXFusion.iconset';icons.mkdir()
        source=ROOT/'assets/nxfusion.png'
        for size in (16,32,128,256,512):
            for scale in (1,2):
                name=f'icon_{size}x{size}'+('@2x' if scale==2 else '')+'.png'
                run('sips','-z',size*scale,size*scale,source,'--out',icons/name)
        run('iconutil','-c','icns',icons,'-o',app/'Contents/Resources/NXFusion.icns')
        info=app/'Contents/Info.plist';data=plistlib.loads(info.read_bytes());data['CFBundleIconFile']='NXFusion.icns';info.write_bytes(plistlib.dumps(data))
        run('codesign','--force','--sign','-',app)
        run('codesign','--verify','--strict','--verbose=2',app)
        (stage/'Applications').symlink_to('/Applications')
        dest=out/('NXFusion-v079-macOS-universal.dmg' if universal else 'NXFusion-v079-macOS-arm64.dmg')
        return create_verified_dmg(stage, dest)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='dist');p.add_argument('--universal',action='store_true');a=p.parse_args();print(build(a.out,a.universal))
