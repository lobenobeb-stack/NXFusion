"""Package NXFusion Studio only. No local engines, SDKs, games, keys, or caches."""
import argparse, os, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
# Explicit root allowlist: no user state, private input or build output can be swept in.
DIRS=('.github','assets','ci','examples','fusioncore','native','tests','windows-launcher','mac-launcher')
FILES=('LICENSE','UPSTREAM-LICENSE.txt','analysis_studio.py','bootstrap.py','console_library.py','studio.py','requirements.txt','Start-NXFusion.cmd','Start-NXFusion.command','NXFusion.exe','TEST-RESULTS-077.txt','TEST-RESULTS-078.txt')

def source_files(root=ROOT):
    root=Path(root)
    files=[root/n for n in FILES]+list(root.glob('*.md'))
    for name in DIRS:
        files.extend(p for p in (root/name).rglob('*') if p.is_file() and not any(part in ('__pycache__','.git','.pytest_cache','build','native-build') for part in p.relative_to(root).parts))
    return sorted({p for p in files if p.is_file() and not p.is_symlink() and p.suffix not in ('.pyc','.pyo','.o','.obj','.dll','.ipa','.nup','.nsp','.xci','.keys','.p12')})

def write_source(dest,root=ROOT,launcher=None):
    root=Path(root);dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        if launcher:
            z.write(launcher, 'NXFusion.exe')
        for p in source_files(root):
            if launcher and p == root/'NXFusion.exe':
                continue
            name=p.relative_to(root).as_posix()
            if p.suffix in ('.sh','.command'):
                info=zipfile.ZipInfo.from_file(p,name)
                info.create_system=3
                info.external_attr=0o100755 << 16
                z.writestr(info,p.read_bytes().replace(b'\r\n',b'\n'),compress_type=zipfile.ZIP_DEFLATED)
            else:z.write(p,name)
    with zipfile.ZipFile(dest) as z:
        if z.testzip():raise RuntimeError('Source ZIP integrity check failed')
        for n in ('studio.py','fusioncore/mac077.py','Start-NXFusion.command','.github/workflows/private-ipa.yml'):
            if n not in z.namelist():raise RuntimeError('Missing packaged file '+n)
    return dest

def build_windows(out, arch='x64'):
    import importlib.util
    spec=importlib.util.spec_from_file_location('build_pe',ROOT/'windows-launcher/build_pe.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    import tempfile
    prefix = 'NXFusion-v077' + ('-arm64' if arch == 'arm64' else '')
    with tempfile.TemporaryDirectory() as temp:
        launcher = mod.build(ROOT, Path(temp)/'NXFusion.exe', arch=arch)
        payload = write_source(out/(prefix+'-Full-Studio-Source.zip'), launcher=launcher)
        exe = mod.build(ROOT, out/(prefix+'-Setup.exe'), installer=payload, arch=arch)
    archive = out/(prefix+'-Windows-Setup.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:z.write(exe,exe.name);z.write(ROOT/'UPDATE-077.md','README-077.md')
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError('Windows archive integrity check failed')
    return archive

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='dist');p.add_argument('--windows',action='store_true');a=p.parse_args();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    if a.windows:
        for arch in ("x64","arm64"):print(build_windows(out,arch))
    else:print(write_source(out/'NXFusion-v077-Mac-Studio.zip'))
