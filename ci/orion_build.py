"""Private Apple Silicon build entry point. Reuses Orion's pinned engine, never the old overlays."""
from __future__ import annotations
import base64, hashlib, json, os, re, shutil, stat, subprocess, sys, urllib.request, zipfile
from pathlib import Path, PurePosixPath
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'orion'))
import install_nxfusion as orion

FORMATS = {'zip','nsp','xci','nsz','xcz','nup'}
CHIPS = {'auto','a13','a14','a15','a16','a17-pro','a18','a19','a20','m-series'}
LEGACY = {'a13','a14','a15','a16'}

def config(env):
    platform=env.get('BUILD_PLATFORM','ios'); chip=env.get('TARGET_CHIP','auto')
    fmt=env.get('GAME_FORMAT','zip'); title=env.get('GAME_TITLE_ID','').strip().upper()
    version=env.get('GAME_VERSION','auto'); program=env.get('GAME_PROGRAM','auto')
    digest=env.get('GAME_SHA256','').strip().lower()
    if platform not in {'ios','mac-app'} or chip not in CHIPS or fmt not in FORMATS: raise ValueError('Invalid target, chip or format')
    if title and not re.fullmatch(r'[0-9A-F]{16}',title): raise ValueError('Invalid title ID')
    if not re.fullmatch(r'auto|v[0-9]+',version): raise ValueError('Invalid version')
    if not re.fullmatch(r'auto|[0-9]{1,4}',program): raise ValueError('Invalid program')
    if digest and not re.fullmatch(r'[0-9a-f]{64}',digest): raise ValueError('Invalid SHA-256')
    return platform,chip,fmt,title,version,program,digest

def root_path():
    root=Path(os.environ['ORION_WORK']).resolve()
    temp=Path(os.environ['RUNNER_TEMP']).resolve()
    if root.parent!=temp or not re.fullmatch(r'nxfusion-[0-9]+-[0-9]+',root.name): raise ValueError('Invalid temporary workspace')
    return root

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not newurl.startswith('https://'): raise ValueError('Download redirect must use HTTPS')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url,path,digest):
    if not url.startswith('https://'): raise ValueError('GAME_ARCHIVE_URL must be a private HTTPS download URL')
    try:
        with urllib.request.build_opener(HTTPSOnly()).open(url,timeout=120) as src, path.open('xb') as dst:
            shutil.copyfileobj(src,dst,1024*1024)
    except Exception:
        raise RuntimeError('Private game download failed. Check the secret URL and permissions.') from None
    if digest and sha(path)!=digest: raise ValueError('Download SHA-256 mismatch')
    if not path.stat().st_size: raise ValueError('Empty download')

def unpack(path,dest):
    dest.mkdir()
    with zipfile.ZipFile(path) as z:
        seen=set(); entries=z.infolist()
        if sum(i.file_size for i in entries)>shutil.disk_usage(dest).free: raise ValueError('Insufficient space to extract game ZIP')
        for i in entries:
            # ZipInfo.filename may normalize backslashes on Windows. Reject the raw archive name.
            raw=i.orig_filename
            if '\\' in raw or '\x00' in raw or raw != i.filename:
                raise ValueError('Unsafe ZIP path')
            p=PurePosixPath(raw)
            if p.is_absolute() or not p.parts or '..' in p.parts or '\\' in i.filename or any(':' in part for part in p.parts): raise ValueError('Unsafe ZIP path')
            key=str(p).casefold()
            if key in seen: raise ValueError('Duplicate ZIP path')
            seen.add(key)
            kind=stat.S_IFMT(i.external_attr>>16)
            if kind not in (0,stat.S_IFREG,stat.S_IFDIR): raise ValueError('Unsupported ZIP entry type')
            if p.name.lower().endswith(('.keys','.key','.pem','.p12')): raise ValueError('Do not include private keys in game ZIP; use the secret')
        for i in entries:
            out=dest.joinpath(*PurePosixPath(i.filename).parts)
            if i.is_dir(): out.mkdir(parents=True,exist_ok=True)
            else:
                out.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as src,out.open('xb') as dst: shutil.copyfileobj(src,dst,1024*1024)
    children=[p for p in dest.iterdir() if p.name not in ('__MACOSX','.DS_Store')]
    return children[0] if len(children)==1 and children[0].is_dir() else dest

def arguments(root,source,key,conf):
    platform,chip,fmt,title,version,program,digest=conf
    output=root/'output'/('nxfusion.ipa' if platform=='ios' else 'NXFusionGame.app')
    args=[sys.executable,str(root/'source/engine/scripts/build_ipa_from_nsp.py'),str(source),'--platform',platform,'--progress','lines','-o',str(output)]
    if key: args+=['-k',str(key)]
    if title: args+=['--title-id',title]
    if version!='auto': args+=['--package',version]
    if program!='auto': args+=['--program',program]
    if platform=='ios' and chip in LEGACY:
        preset=root/'legacy.env';preset.write_text(orion.LEGACY_ENV,encoding='utf-8')
        args+=['--env-file',str(preset)]
    return args,output

def prepare(root):
    config(os.environ);root.mkdir(parents=True,exist_ok=True)
    source=root/'source';orion.checkout(source);orion.verify_legacy_sources(source)
    subprocess.run([sys.executable,'tools/engine.py','sync'],cwd=source,check=True)
    subprocess.run([sys.executable,'tools/engine.py','stale'],cwd=source,check=True)
    subprocess.run([sys.executable,'scripts/build_ipa_from_nsp.py','--help'],cwd=source/'engine',check=True)
    print('Engine and CLI preflight passed. No game or device tested.')

def build(root):
    conf=config(os.environ);platform,chip,fmt,*_,digest=conf
    game=root/'input';game.mkdir();out=root/'output';out.mkdir()
    url=os.environ.pop('GAME_ARCHIVE_URL',''); encoded=os.environ.pop('KEYS_BASE64','')
    package=game/('game.'+fmt);download(url,package,digest)
    if fmt=='zip': source=unpack(package,root/'extracted')
    elif fmt=='nup': source=package
    else: source=game # the original CLI takes a directory for individual NSP/XCI/NSZ/XCZ files
    key=None
    if encoded:
        key=root/'prod.keys'
        try: data=base64.b64decode(encoded,validate=True)
        except ValueError: raise ValueError('Invalid KEYS_BASE64 secret') from None
        if not data: raise ValueError('Empty keys secret')
        fd=os.open(key,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f: f.write(data)
    if fmt in {'nsp','xci','nsz','xcz'} and not key: raise ValueError('This input requires your own KEYS_BASE64 secret')
    args,output=arguments(root,source,key,conf)
    subprocess.run(args,cwd=root/'source/engine',check=True)
    if platform=='ios':
        if not output.is_file(): raise RuntimeError('Builder returned no IPA')
        with zipfile.ZipFile(output) as z:
            if not any(re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',n) for n in z.namelist()) or z.testzip() is not None: raise RuntimeError('IPA structure or CRC check failed')
        final=output
    else:
        if not (output/'Contents/Info.plist').is_file(): raise RuntimeError('Builder returned no macOS app')
        final=out/'NXFusionGame-macOS.zip'
        subprocess.run(['ditto','-c','-k','--sequesterRsrc','--keepParent',str(output),str(final)],check=True)
        shutil.rmtree(output)
    (out/'SHA256.txt').write_text(f'{sha(final)}  {final.name}\n')
    (out/'build-report.json').write_text(json.dumps({'engine_checkout':orion.PIN,'platform':platform,'target_chip':chip,'legacy_preset':platform=='ios' and chip in LEGACY,'source_sha256':sha(package),'artifact':final.name,'device_gameplay_verified':False},indent=2)+'\n')
    print('Build output validated for packaging only; gameplay remains untested.')

def main():
    if len(sys.argv)!=2 or sys.argv[1] not in {'prepare','build','cleanup'}: raise ValueError('Choose prepare, build or cleanup')
    root=root_path();cmd=sys.argv[1]
    if cmd=='cleanup':
        if root.exists(): shutil.rmtree(root)
    else: globals()[cmd](root)

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
        print('NXFusion build stopped:',exc,file=sys.stderr);sys.exit(1)
