"""Maintain a local, attributed NXNative source fork. No NX2Apple dependency."""
import json, os, re, shutil, subprocess, tempfile
from pathlib import Path

UPSTREAM='https://github.com/seedds/nxnative.git'
PIN='d70a4b723c051c527ec66aaf9e5e4cc99d28067d'
BRANCH='nxfusion/runtime-0.46'
P3R='040091C0232EE000'
P3R_BUILD='d6c415c3d1ff71490b10784f46ec5c2a'

class EngineError(RuntimeError): pass

def git(root,*args,log=None):
    cmd=['git','-C',str(root),*map(str,args)]
    if log is None:
        r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace',check=False)
        if r.returncode:raise EngineError(f'Git {args[0]} failed: {r.stderr.strip()}')
        return r.stdout.strip()
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',stdin=subprocess.DEVNULL) as p:
        for line in p.stdout:log(line.rstrip())
        if p.wait():raise EngineError(f'Git {args[0]} failed; inspect console output')


def status(root):
    root=Path(root).resolve()
    if not (root/'scripts/build_ipa_from_nsp.py').is_file() or not (root/'dm/host').is_dir():raise EngineError('Not a local NXNative-derived runtime source checkout')
    head=git(root,'rev-parse','HEAD')
    ancestors=subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',PIN,head],capture_output=True).returncode
    branch=git(root,'rev-parse','--abbrev-ref','HEAD')
    dirty=bool(git(root,'status','--porcelain'))
    return {'engine':'NXNative-derived local source fork','base_pin':PIN,'head':head,'contains_base_pin':ancestors==0,'branch':branch,'dirty':dirty,'path':str(root),'nx2apple_required':False,'playable_verified':False}


def setup(dest,source=None,log=print):
    """Shallow fetch the reviewed pin into a NEW location; never change the original checkout."""
    dest=Path(dest).resolve()
    if dest.exists():raise EngineError('Destination exists; choose a new folder. No existing source will be overwritten.')
    dest.parent.mkdir(parents=True,exist_ok=True)
    if source is not None:
        source=Path(source).resolve()
        if not source.is_dir():raise EngineError('Local reference checkout does not exist')
        if git(source,'rev-parse',PIN+'^{commit}')!=PIN:raise EngineError('Local reference does not have the required revision')
    tmp=Path(tempfile.mkdtemp(prefix='.nxfusion-engine-',dir=dest.parent))
    try:
        log('[Engine 1/3] Initialize isolated source repository')
        git(tmp,'init',log=log)
        git(tmp,'config','core.autocrlf','false')
        git(tmp,'remote','add','upstream',UPSTREAM)
        # Fetch only the exact reviewed commit. Existing reference checkout avoids Internet transfer.
        log('[Engine 2/3] Fetch reviewed runtime base '+PIN)
        git(tmp,'-c','http.version=HTTP/1.1','fetch','--depth=1',str(source) if source is not None else 'upstream',PIN,log=log)
        if git(tmp,'rev-parse','FETCH_HEAD')!=PIN:raise EngineError('Fetched revision did not match pin')
        git(tmp,'checkout','-b',BRANCH,'FETCH_HEAD',log=log)
        log('[Engine 3/3] Verify checkout and attribution')
        info=status(tmp)
        if info['head']!=PIN or info['branch']!=BRANCH or info['dirty']:raise EngineError('New engine checkout failed integrity checks')
        if not any((tmp/n).is_file() for n in ('LICENSE','LICENSE.md','LICENSE.txt','COPYING')):raise EngineError('Upstream license missing; refusing to create distribution checkout')
        if dest.exists():raise EngineError('Destination appeared during setup; not overwriting')
        tmp.rename(dest)
        log('[Ready] Local NXFusion runtime branch created; upstream license retained. Not a new independent translator.')
        return status(dest)
    finally:
        if tmp.exists():shutil.rmtree(tmp)


def catalog(root):
    """Read actual game.tsv files, never count a profile as a playable game."""
    root=Path(root).resolve(); info=status(root);profiles=[]
    for path in sorted((root/'dm/games').glob('*/game.tsv')):
        if not re.fullmatch('[0-9A-Fa-f]{16}',path.parent.name):continue
        values={}; builds=[]
        for line in path.read_text(encoding='utf-8',errors='replace').splitlines():
            if not line or line.startswith('#'):continue
            p=line.split('\t');k=p[0].strip()
            if len(p)<2:continue
            if k=='build':builds.append({'fields':p[1:]})
            elif k in ('title_id','name','package','program_id','mem_alias','app_pool','fps_target'):values[k]=p[1]
        profiles.append({'profile_id':path.parent.name.upper(),**values,'builds':builds,'compatibility':'profile_present_device_untested'})
    return {'engine':info,'profile_count':len(profiles),'profiles':profiles}


def p3r_probe(module,out,log=print):
    """Disassemble a bounded window around the documented P3R reservation. Read-only."""
    from .__main__ import survey
    from .build import load_module,dump_json
    module=Path(module).resolve();out=Path(out).resolve()
    meta=survey(module)
    if not meta['build_id'].lower().startswith(P3R_BUILD):raise EngineError('Expected P3R v262144 main build '+P3R_BUILD+'; no other build analyzed at this offset')
    if out.exists():raise EngineError('Choose a new diagnostic output folder')
    try:from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
    except ImportError:raise EngineError('Install Capstone using py -3.12 -m pip install capstone') from None
    out.parent.mkdir(parents=True,exist_ok=True)
    meta=load_module(module,out,log)
    start=0x1825e80;end=0x1825f80
    text_end=meta['segments'][0]['size']
    if end>text_end:raise EngineError('Reservation window outside executable text')
    with (out/'image.bin').open('rb') as f:f.seek(start);raw=f.read(end-start)
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
    rows=[{'offset':f'0x{i.address:x}','mnemonic':i.mnemonic,'operands':i.op_str} for i in md.disasm(raw,start)]
    if len(rows)*4!=len(raw):raise EngineError('Window contains undecoded instructions; no automatic patch')
    report={'title_id':P3R,'build_id':meta['build_id'],'option_string_present':meta['ue_address_option_present'],'reference_site':'0x1825f04','instructions':rows,'status':'diagnostic_only','modified':False,'playable_verified':False}
    dump_json(out/'reservation-probe.json',report)
    for i in rows:log(f"{i['offset']}: {i['mnemonic']} {i['operands']}")
    log('[Probe] Read-only diagnostic. No memory patch applied.')
    return out/'reservation-probe.json'
