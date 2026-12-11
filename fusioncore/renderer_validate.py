"""Compile the actual pinned CPU renderer twice, compare a bounded synthetic corpus.
The source checkout is read-only. Independent decoding is mandatory for an
independent pass. No GPU, game or network compatibility is inferred.
"""
import hashlib, os, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image
from .build import BuildError, dump_json
from .renderer_audit import BLOBS, PIN, blob_id, audit
from .runtime_patch import REL, transform

FORMATS=(130,131,132,133,134,135,140,141,142,143,150,151,152,153)
COLOR=(130,132,134,152)
COUNT=128
RECORD=256
PREFIX='dm/gfx/tex/'


def _run(args, timeout=180):
    r=subprocess.run([str(x) for x in args],capture_output=True,timeout=timeout,stdin=subprocess.DEVNULL)
    if r.returncode:raise BuildError(f'Tool failed ({r.returncode}): '+r.stderr.decode('utf-8','replace')[-2000:])
    return r.stdout


def _pinned(root,rel):
    data=_run(['git','-C',root,'show',f'{PIN}:{rel}'],30)
    if blob_id(data)!=BLOBS[rel]:raise BuildError('Pinned renderer blob mismatch: '+rel)
    return data


def _compile(root,cc,source,header,tables):
    root.mkdir();(root/'bc_soft.c').write_bytes(source);(root/'bc_soft.h').write_bytes(header);(root/'bc_tables.inc').write_bytes(tables)
    exe=root/('corpus.exe' if os.name=='nt' else 'corpus')
    harness=Path(__file__).resolve().parent.parent/'native'/'renderer_corpus.c'
    flags=['-std=c11','-O2','-I',root]
    if __import__('sys').platform=='darwin':flags+=['-fblocks']
    _run([cc,*flags,harness,root/'bc_soft.c','-o',exe]);data=_run([exe],60)
    if len(data)!=len(FORMATS)*COUNT*RECORD:raise BuildError('Renderer corpus returned unexpected output length')
    return data


def records(data,pf):
    start=FORMATS.index(pf)*COUNT*RECORD
    return [(data[i:i+128],data[i+128:i+256]) for i in range(start,start+COUNT*RECORD,RECORD)]


def _astc_decode(blocks,decoder,root,name):
    # 16 x 8 blocks in a single image. ASTC linear LDR 4x4 header.
    if len(blocks)!=COUNT or any(len(b)!=16 for b in blocks):raise BuildError('Invalid ASTC corpus')
    w,h=64,32
    src=root/(name+'.astc');dest=root/(name+'.png')
    src.write_bytes(b'\x13\xab\xa1\x5c\x04\x04\x01'+w.to_bytes(3,'little')+h.to_bytes(3,'little')+b'\x01\x00\x00'+b''.join(blocks))
    if decoder=='mesa':
        from .mesa_astc import decode
        raw,_=decode(src.read_bytes())
    else:
        _run([decoder,'-dl',src,dest],120)
        with Image.open(dest) as img:
            if img.size!=(w,h) or img.format!='PNG':raise BuildError('Unexpected independent decoder output')
            raw=img.convert('RGBA').tobytes()
    return [b''.join(raw[((i//16*4+y)*w+i%16*4)*4:((i//16*4+y)*w+i%16*4+4)*4] for y in range(4)) for i in range(COUNT)]


def compare_corpus(before,after,decoder=None,root=None):
    if any(len(x)!=len(FORMATS)*COUNT*RECORD for x in (before,after)):raise BuildError('Invalid corpus data')
    raw_regressions=0;other_regressions=0;changed=0;rows=[]
    for pf in FORMATS:
        b,a=records(before,pf),records(after,pf)
        raw_regressions+=sum(x[0]!=y[0] for x,y in zip(b,a))
        if pf not in (130,131,132,133,134,135,152,153):other_regressions+=sum(x[1]!=y[1] for x,y in zip(b,a))
        else:changed+=sum(x[1]!=y[1] for x,y in zip(b,a))
    for pf in COLOR:
        # The sRGB variant uses the same encoded bytes as its corresponding
        # linear format. Check it without claiming sRGB GPU sampling validation.
        for data in (before,after):
            if records(data,pf)!=records(data,pf+1):other_regressions+=1
        if decoder is None:continue
        b,a=records(before,pf),records(after,pf)
        bd=_astc_decode([r[1][:16] for r in b],decoder,root,f'{pf}-base')
        ad=_astc_decode([r[1][:16] for r in a],decoder,root,f'{pf}-new')
        if pf==130:
            expected=bytes((255,0,0,255))*16
            if bd[3]!=expected or ad[3]!=expected:other_regressions+=1
        def peak(x,y):return max(abs(v-w) for v,w in zip(x,y))
        pairs=[(peak(ref[0][:64],x),peak(ref[0][:64],y)) for ref,x,y in zip(b,bd,ad)]
        rows.append({'metal_format':pf,'blocks':COUNT,'improved':sum(y<x for x,y in pairs),'unchanged':sum(y==x for x,y in pairs),'regressed':sum(y>x for x,y in pairs),'worst_baseline':max(x for x,y in pairs),'worst_candidate':max(y for x,y in pairs)})
    regressions=sum(r['regressed'] for r in rows)
    status='failed' if raw_regressions or other_regressions or regressions else 'independent_cpu_corpus_passed' if decoder is not None else 'cpu_corpus_passed_decoder_required'
    return {'status':status,'blocks_per_renderer':COUNT*len(FORMATS),'raw_decode_regressions':raw_regressions,'other_output_regressions':other_regressions,'changed_astc_blocks':changed,'independently_decoded_blocks_per_renderer':COUNT*len(rows),'independent_results':rows,'gpu_verified':False,'gameplay_verified':False}


def validate(root,out,compiler=None,decoder=None,log=print):
    root=Path(root).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='renderer-validation-',dir=out));report={'schema':1,'revision':PIN,'status':'failed','gpu_verified':False,'gameplay_verified':False}
    try:
        from .windows_build import status
        status(root)
        if audit(root)['status'] not in ('reviewed_source_present','reviewed_experimental_patch_present','reviewed_gpu_hook_present'):
            raise BuildError('Reviewed renderer source files differ from the pinned baseline; validation refused.')
        cc=Path(compiler).resolve() if compiler else shutil.which('clang') or shutil.which('cc')
        if not cc or not Path(cc).is_file():raise BuildError('Install or select a trusted native C compiler (clang or cc).')
        if decoder is not None and decoder!='mesa':
            decoder=Path(decoder).resolve()
            if not decoder.is_file():raise BuildError('Selected independent Arm astcenc executable does not exist.')
        original=_pinned(root,REL);header=_pinned(root,PREFIX+'bc_soft.h');tables=_pinned(root,PREFIX+'bc_tables.inc');candidate=transform(original)
        report.update(original_blob=blob_id(original),candidate_blob=blob_id(candidate),compiler=str(cc),decoder=str(decoder) if decoder else None,decoder_backend='Mesa software OpenGL' if decoder=='mesa' else 'explicit Arm astcenc' if decoder else None)
        with tempfile.TemporaryDirectory(prefix='nxf-cpu-') as temp:
            work=Path(temp);log('Compiling exact original renderer C source');before=_compile(work/'baseline',cc,original,header,tables)
            log('Compiling exact patched renderer C source');after=_compile(work/'candidate',cc,candidate,header,tables)
            report.update(compare_corpus(before,after,decoder,work));report.update(baseline_corpus_sha256=hashlib.sha256(before).hexdigest(),candidate_corpus_sha256=hashlib.sha256(after).hexdigest())
        log('Renderer validation: '+report['status'])
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        report['error']=str(exc);log('Renderer validation failed: '+str(exc))
    dump_json(job/'renderer-validation.json',report)
    return job,report


def validate_and_install(root,out,compiler=None,decoder=None,log=print):
    """Require a fresh successful independent corpus run before modifying the checkout."""
    if decoder is None:raise BuildError('Select a trusted independent Arm astcenc decoder or Linux Mesa backend before validated installation.')
    job,report=validate(root,out,compiler,decoder,log)
    if report['status']!='independent_cpu_corpus_passed':
        raise BuildError('Renderer approval refused; validation did not pass. Report: '+str(job))
    from .runtime_patch import install
    result=install(root)
    if result['blob']!=report['candidate_blob']:raise BuildError('Installed renderer differs from validated candidate')
    result.update(status='cpu_corpus_validated_patch_installed',validation_report=str(job/'renderer-validation.json'),gpu_verified=False,gameplay_verified=False)
    dump_json(job/'installation.json',result)
    return job,result
