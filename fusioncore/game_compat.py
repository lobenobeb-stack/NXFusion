"""Read-only game/profile identity checks, never claims gameplay compatibility."""
import hashlib, re, struct
from pathlib import Path
from .build import BuildError


def profile(root, title):
    if not re.fullmatch(r"[0-9A-Fa-f]{16}",title):raise BuildError("Enter an actual 16-digit title ID")
    path=Path(root)/'dm/games'/title.upper()/'game.tsv'
    if not path.is_file():return None
    rows={};builds={}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        key,*values=(v.strip() for v in line.split('\t'))
        if key=='build' and len(values)>=2 and re.fullmatch(r'v\d+',values[0]):
            mods={}
            for field in values[2:]:
                name,sep,bid=field.partition('=')
                if sep and re.fullmatch(r'[A-Za-z0-9_]+',name) and re.fullmatch(r'[0-9a-fA-F]{32}',bid):mods[name]=bid.lower()
            builds[values[0]]={'display':values[1],'modules':mods}
        elif values:rows[key]=values[0]
    package=rows.get('package')
    return {'id':title.upper(),'name':rows.get('name',title),'builds':builds,'recommended':package if package in builds else None,'programs':rows.get('programs',''),'shader_versions':rows.get('shader_versions','').split()}


def npdm_id(path):
    with Path(path).open('rb') as f:
        h=f.read(0x80)
        if len(h)<0x80 or h[:4]!=b'META':raise BuildError('Invalid NPDM header: '+str(path))
        off,size=struct.unpack_from('<II',h,0x70)
        f.seek(0,2);length=f.tell()
        if size<24 or off<0x80 or off+size>length:raise BuildError('Invalid NPDM ACI0 bounds: '+str(path))
        f.seek(off);aci=f.read(24)
        if aci[:4]!=b'ACI0':raise BuildError('Missing NPDM ACI0 section: '+str(path))
        return f'{struct.unpack_from("<Q",aci,16)[0]:016X}'


def nso_id(path):
    with Path(path).open('rb') as f:h=f.read(0x100)
    if len(h)!=0x100 or h[:4]!=b'NSO0':raise BuildError('Invalid NSO executable header: '+str(path))
    # The reviewed runtime uses the first 16 bytes, not the padded 32-byte field.
    return h[0x40:0x50].hex()


def module_check(exefs, expected):
    exefs=Path(exefs);checks=[]
    for name,bid in sorted(expected.items()):
        path=exefs/name
        if not path.is_file():actual=None;state='missing'
        else:
            actual=nso_id(path);state='match' if actual==bid else 'mismatch'
        checks.append({'module':name,'expected':bid,'actual':actual,'status':state})
    return checks


def audit(root,source,title,version,*,allow_provisional=False):
    title=title.upper();source=Path(source)
    if not re.fullmatch(r"v\d+",version):raise BuildError("Enter the numeric version as v<number>")
    if not source.exists():raise BuildError("Game input does not exist")
    nup=None
    p=profile(root,title)
    rec={'schema':1,'title_id':title,'version':version,'profile':p,'platform':'Switch 2' if title.startswith('04') else 'Switch' if title.startswith('01') else 'unknown','input_kind':'package_folder','available_versions':None,'module_checks':[],'blockers':[],'warnings':[],'playable_verified':False}
    if source.is_file() and source.suffix.lower()=='.nup':rec['input_kind']='nup';nup=source
    elif source.is_dir():
        # Same input precedence as the reviewed runtime; package files beat dumps.
        packages=[x for x in source.iterdir() if x.is_file() and x.suffix.lower() in ('.nsp','.nsz','.xci','.xcz')]
        nups=[x for x in source.iterdir() if x.is_file() and x.suffix.lower()=='.nup']
        if not packages and nups:
            rec['input_kind']='nup'
            if len(nups)!=1:rec['blockers'].append('More than one NUP in this folder; select one NUP file.')
            else:nup=nups[0]
        elif not packages and (source/'base').is_dir():
            rec['input_kind']='dump'
            base=source/'base';updates=source/'updates';versions={'v0':base}
            if updates.is_dir():
                for d in updates.iterdir():
                    if d.is_dir() and re.fullmatch(r'\d+',d.name):
                        k='v'+str(int(d.name))
                        if k in versions:rec['blockers'].append('Duplicate numeric update version: '+k)
                        versions[k]=d
            rec['available_versions']=sorted(versions,key=lambda x:int(x[1:]))
            try:
                if npdm_id(base/'exefs/main.npdm')!=title:rec['blockers'].append('Base NPDM program ID differs from the selected title.')
            except (OSError,BuildError) as e:rec['blockers'].append(str(e))
            chosen=versions.get(version)
            if not chosen:rec['blockers'].append('Selected update is absent from the dump.')
            else:
                if not (chosen/'romfs').is_dir():rec['blockers'].append('Selected dump version has no complete RomFS directory.')
                try:
                    if npdm_id(chosen/'exefs/main.npdm')!=title:rec['blockers'].append('Selected update NPDM program ID differs from the selected title.')
                    nso_id(chosen/'exefs/main')
                    if p and version in p['builds']:
                        rec['module_checks']=module_check(chosen/'exefs',p['builds'][version]['modules'])
                        if any(x['status']!='match' for x in rec['module_checks']):rec['blockers'].append('Executable build IDs differ from registered profile; fixed-address game patches cannot be trusted.')
                except (OSError,BuildError) as e:rec['blockers'].append(str(e))
    if nup is not None:
        try:
            rec['available_versions']=nup_versions(nup)
            if rec['available_versions'] is None:rec['warnings'].append('Large NUP metadata deferred to runtime.')
            elif version not in rec['available_versions']:rec['blockers'].append('Selected update is absent from NUP metadata.')
            rec['warnings'].append('NUP metadata is not proof of executable identity; runtime must verify the actual contents.')
        except (OSError,BuildError) as e:rec['blockers'].append(str(e))
    if not p and rec['input_kind'] in ('nup','dump'):
        if allow_provisional:rec['warnings'].append('No registered profile: explicitly approved experimental generation in the newer backend.')
        else:rec['blockers'].append('This runtime requires an installed profile for NUP and extracted dumps; provisional survey only supports package inputs.')
    if p and version not in p['builds']:rec['warnings'].append('Selected update is not registered in the installed runtime; derived profile is unverified.')
    if p and p['programs']:rec['warnings'].append('Multi-program title: individual programs may have different compatibility.')
    if p and rec['available_versions'] is not None:
        missing=[v for v in p['shader_versions'] if v not in rec['available_versions']]
        if missing:rec['warnings'].append('Profile shader-table source versions not in dump: '+', '.join(missing))
    rec['status']='blocked' if rec['blockers'] else 'registered_dump_modules_match' if rec['module_checks'] and all(x['status']=='match' for x in rec['module_checks']) else 'runtime_verification_required'
    return rec

# NUP v1 metadata is an untrusted declaration, not authenticated game identity.
# Full file checks and NPDM identification remain the runtime's responsibility.
SUPER=struct.Struct('<4sHHQQ32sQQII16s32s')
TOC=struct.Struct('<4sIQQQQQ')
PKG=struct.Struct('<QIIIIBBHIQI20x')

def nup_versions(path):
    with Path(path).open('rb') as f:
        raw=f.read(SUPER.size)
        if len(raw)!=SUPER.size:raise BuildError('Truncated NUP header')
        magic,hsize,_,off,size,digest,blob,length,count,flags,_,_=SUPER.unpack(raw)
        f.seek(0,2)
        if magic!=b'NUP\x01' or hsize<SUPER.size or off!=hsize or flags or length!=f.tell() or not count or size<TOC.size or off+size>blob or blob>length or blob%16:raise BuildError('Invalid NUP v1 header or truncated file')
        if size>128*1024*1024:return None
        f.seek(off);data=f.read(size)
    if hashlib.sha256(data).digest()!=digest:raise BuildError('NUP table of contents checksum mismatch')
    magic,n,dirs,files,pool,pool_size,_=TOC.unpack_from(data)
    need=TOC.size+n*PKG.size+dirs*24+files*80
    if magic!=b'TOC\x01' or n!=count or need>len(data) or pool<need or pool+pool_size>len(data) or (pool-need)%4:raise BuildError('Malformed NUP table of contents')
    versions=set();base=0
    for i in range(n):
        tid,root,exefs,romfs,ver,kind,flags,r1,r2,meta,meta_size=PKG.unpack_from(data,TOC.size+i*PKG.size)
        if kind>4 or flags&~1 or r1 or r2 or root>=dirs or any(x!=0xffffffff and x>=dirs for x in (exefs,romfs)) or (meta_size and meta+meta_size>length):raise BuildError('Malformed NUP package record')
        if kind==0:base+=1;versions.add('v0')
        if kind==1:
            k='v'+str(ver)
            if not ver or k in versions:raise BuildError('Invalid or duplicate NUP update version')
            versions.add(k)
    if base!=1:raise BuildError('NUP requires exactly one base package (may be an empty placeholder)')
    return sorted(versions,key=lambda x:int(x[1:]))
