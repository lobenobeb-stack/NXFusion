"""Assemble the NXFusion Mac bundle; compile and verify the actual DMG for Apple Silicon."""
import argparse, plistlib, shutil, subprocess, sys, tempfile
from pathlib import Path
from ci.package_release import ROOT, source_files

from fusioncore.release import VERSION, BUILD, NAME

LAUNCHER_MIN = '13.0'

def assemble(app,executable,root=ROOT):
    app=Path(app);root=Path(root);contents=app/'Contents';payload=contents/'Resources/Studio';mac=contents/'MacOS';mac.mkdir(parents=True)
    dest=mac/'NXFusion';shutil.copy2(executable,dest);dest.chmod(0o755)
    for source in source_files(root):
        rel=source.relative_to(root)
        if rel.parts[0] in ('.github','tests','windows-launcher','mac-launcher') or rel.suffix.lower() in ('.exe','.cmd','.bat'):continue
        target=payload/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    if not (payload/'bootstrap.py').is_file() or not (payload/'fusioncore/mac077.py').is_file():raise RuntimeError('Incomplete Studio payload')
    plist={'CFBundleName':'NXFusion','CFBundleDisplayName':'NXFusion Studio','CFBundleIdentifier':'org.nxfusion.studio','CFBundleExecutable':'NXFusion','CFBundlePackageType':'APPL','CFBundleVersion':BUILD,'CFBundleShortVersionString':VERSION,'LSMinimumSystemVersion':LAUNCHER_MIN,'LSArchitecturePriority':['arm64'],'NSHighResolutionCapable':True,'LSUIElement':True}
    (contents/'Info.plist').write_bytes(plistlib.dumps(plist))
    return app

def run(*args):subprocess.run([str(a) for a in args],check=True)

def build(out):
    if sys.platform!='darwin':raise RuntimeError('DMG packaging requires macOS')
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nxfusion-dmg-') as temp:
        work=Path(temp);bin=work/'launcher';stage=work/'stage';stage.mkdir()
        run('xcrun','--sdk','macosx','swiftc','-target',f'arm64-apple-macos{LAUNCHER_MIN}','-O',ROOT/'mac-launcher/main.swift','-framework','AppKit','-o',bin)
        run('xcrun','lipo',bin,'-verify_arch','arm64')
        app=assemble(stage/'NXFusion.app',bin)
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
        dest=out/f'{NAME}-macOS-arm64.dmg'
        if dest.exists():raise FileExistsError(dest)
        run('hdiutil','create','-volname','NXFusion Studio','-srcfolder',stage,'-format','UDZO',dest)
        run('hdiutil','verify',dest)
        return dest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='dist');a=p.parse_args();print(build(a.out))
