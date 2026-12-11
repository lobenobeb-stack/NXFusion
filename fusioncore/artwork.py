"""Bounded, read-only discovery of artwork in authorized local dumps and builds."""
from pathlib import Path, PurePosixPath
from io import BytesIO
import hashlib, plistlib, zipfile, re
from PIL import Image, ImageOps

MAX_ART = 16 * 1024 * 1024
MAX_PIXELS = 16_777_216
MAX_PLIST = 1024 * 1024


def _image(data):
    if not data or len(data)>MAX_ART:return None
    try:
        with Image.open(BytesIO(data)) as im:
            if im.width*im.height>MAX_PIXELS:return None
            im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1920,1080))
            buf=BytesIO();im.save(buf,format='JPEG',quality=92);return buf.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError):return None


def _read(p,limit=MAX_ART):
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size>limit:return None
        with p.open('rb') as f:return f.read(limit+1)
    except OSError:return None


def _plist(data):
    try:
        if not data or len(data)>MAX_PLIST:return {}
        v=plistlib.loads(data);return v if isinstance(v,dict) else {}
    except Exception:return {}


def _icon_names(info):
    names=[]
    def add(v):
        if isinstance(v,str) and re.fullmatch(r'[\w .@~-]{1,150}',v) and v not in ('.','..'):names.append(v)
    def files(v):
        if isinstance(v,dict):
            for k in ('CFBundleIconName','CFBundleIconFile'):add(v.get(k))
            vv=v.get('CFBundleIconFiles',[])
            if isinstance(vv,list):
                for x in vv:add(x)
    files(info)
    for key in ('CFBundleIcons','CFBundleIcons~ipad'):
        v=info.get(key)
        if isinstance(v,dict):files(v.get('CFBundlePrimaryIcon'))
    return names+['AppIcon','icon','Icon']


def _rank(name,names):
    p=PurePosixPath(name);n=p.name.casefold();stem=p.stem.casefold()
    if p.suffix.casefold() not in ('.png','.jpg','.jpeg','.icns','.webp'):return None
    for i,v in enumerate(names):
        k=PurePosixPath(v).stem.casefold()
        if stem==k or stem.startswith(k+'@') or stem.startswith(k+'~') or (k=='appicon' and re.fullmatch(r'appicon\d+(?:x\d+)?(?:@\dx)?(?:~ipad)?',stem)):
            return i,0 if '@3x' in n else 1 if '@2x' in n else 2,n
    return None


def _best(candidates,read,names):
    ranked=[]
    for item,name in candidates:
        score=_rank(name,names)
        if score is not None:ranked.append((score,name,item))
    for _,_,item in sorted(ranked,key=lambda v:(v[0],v[1]))[:24]:
        data=_image(read(item))
        if data:return data
    return None


def inspect_art(source):
    """Returns name, icon JPEG bytes, kind. Never extracts archive contents to disk."""
    p=Path(source);kind='source';info={};icon=None
    if p.is_file() and p.suffix.lower()=='.ipa':
        kind='ipa'
        try:
            with zipfile.ZipFile(p) as z:
                entries=z.infolist()
                roots=[x for x in entries if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',x.filename)]
                if len(roots)!=1:return {'kind':kind,'name':p.stem,'icon':None}
                root=roots[0].filename.rsplit('/',1)[0]+'/'
                def read(e,limit=MAX_ART):
                    if e.file_size>limit or e.flag_bits&1:return None
                    with z.open(e) as f:return f.read(limit+1)
                info=_plist(read(roots[0],MAX_PLIST))
                icon=_best(((e,e.filename[len(root):]) for e in entries if e.filename.startswith(root) and '/' not in e.filename[len(root):]),read,_icon_names(info))
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError,NotImplementedError):pass
    elif p.is_dir() and p.suffix.lower()=='.app':
        kind='app';info=_plist(_read(p/'Contents/Info.plist',MAX_PLIST) or _read(p/'Info.plist',MAX_PLIST))
        dirs=[p/'Contents/Resources',p]
        candidates=[]
        for d in dirs:
            if d.is_dir() and not d.is_symlink():
                candidates.extend((x,x.name) for x in d.iterdir() if x.is_file())
        icon=_best(candidates,_read,_icon_names(info))
    else:
        root=p if p.is_dir() else p.parent
        if p.name=='main' and root.name.lower()=='exefs':root=root.parent
        # Only conventional control/extraction locations. No recursive scan of RomFS.
        dirs=[root,root/'control',root/'Control',root/'exefs',root/'ExeFS']
        for parent in (root,root/'extract'):
            if parent.is_dir() and not parent.is_symlink():
                versions=sorted((x for x in parent.iterdir() if x.is_dir() and not x.is_symlink() and re.fullmatch(r'v\d+',x.name)),key=lambda x:int(x.name[1:]),reverse=True)[:12]
                for v in versions:dirs.extend((v,v/'control',v/'Control'))
        for d in dirs:
            if not d.is_dir() or d.is_symlink():continue
            for name in ('icon.jpg','icon.png','icon_AmericanEnglish.dat','icon_AmericanEnglish.jpg','icon_English.dat'):
                icon=_image(_read(d/name))
                if icon:break
            if icon:break
    name=next((info[k] for k in ('CFBundleDisplayName','CFBundleName') if isinstance(info.get(k),str) and info[k].strip()),p.stem if p.is_file() or kind=='app' else p.name)
    return {'kind':kind,'name':name[:160],'icon':icon}


def store_icon(data,base):
    if not data:return ''
    root=Path(base)/'art';root.mkdir(parents=True,exist_ok=True)
    dest=root/(hashlib.sha256(data).hexdigest()+'.jpg')
    if not dest.exists():
        import tempfile,os
        with tempfile.NamedTemporaryFile(dir=root,suffix='.tmp',delete=False) as f:f.write(data);tmp=Path(f.name)
        try:os.replace(tmp,dest)
        finally:tmp.unlink(missing_ok=True)
    return str(dest)


def export_build_icon(job, work, version):
    """Best effort after successful packing; never modifies the IPA or game source."""
    job,work=Path(job),Path(work)
    if not re.fullmatch(r'v\d+',version):return False
    try:
        for p in (work/'extract'/version,work/version,job/'game.ipa'):
            if not p.exists():continue
            data=inspect_art(p)['icon']
            if data:
                (job/'library-icon.jpg').write_bytes(data);return True
    except (OSError,ValueError,RuntimeError):pass
    return False
