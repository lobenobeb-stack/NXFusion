"""Exact-source opt-in NVN packaged-texture GPU hook. No default activation."""
import json, os, subprocess, tempfile
from pathlib import Path
from .build import BuildError
from .renderer_audit import PIN, BLOBS, blob_id
REL='dm/gfx/nvn/nvn_mtl.m'
ANCHOR='static id<MTLTexture> pkg_upload_(const tex_t *t, uint64_t *stamp, id<MTLTexture> reuse, MTLTextureUsage keep) {'
CALL='bc_soft_decode(bcs, raw + zi * pitch * rows, pitch, w, h, (uint8_t *)stg.contents + off + zi * dpitch * drows, dpitch);'
NATIVE=Path(__file__).resolve().parent.parent/'native'

def transform(original):
    if blob_id(original)!=BLOBS[REL]:raise BuildError('GPU hook requires exact reviewed renderer blob')
    s=original.decode('utf-8')
    if s.count(ANCHOR)!=1 or s.count(CALL)!=1:raise BuildError('GPU hook anchors changed')
    shader=(NATIVE/'astc_fast.metal').read_text(encoding='utf-8')
    # The upstream CPU decoder rounds BC interpolation; match it in the
    # embedded kernel rather than changing the separate NXFusion GPU tests.
    edits={'(2*x+y)/3':'(2*x+y+1)/3','(x+2*y)/3':'(x+2*y+1)/3','(x+y)/2':'(x+y+1)/2','((8-ai)*aa+(ai-1)*ab)/7':'((8-ai)*aa+(ai-1)*ab+3)/7','((6-ai)*aa+(ai-1)*ab)/5':'((6-ai)*aa+(ai-1)*ab+2)/5'}
    for a,b in edits.items():
        if shader.count(a)!=1:raise BuildError('GPU shader anchor changed: '+a)
        shader=shader.replace(a,b)
    # Adjacent Objective-C string literals form one NSString constant.
    literal='@'+ '\n'.join(json.dumps(line+'\n',ensure_ascii=True) for line in shader.splitlines())
    helper=(NATIVE/'nvn_gpu_hook.inc').read_text(encoding='utf-8').replace('FUSION_SHADER_SOURCE',literal)
    return s.replace(ANCHOR,'#import <dispatch/dispatch.h>\n'+helper+'\n'+ANCHOR,1).replace(CALL,'if (!fusion_gpu_bc_upload'+CALL[len('bc_soft_decode'): -1]+') '+CALL,1).encode('utf-8')

def install(root,remove=False):
    from .windows_build import status
    root=Path(root).resolve();status(root);p=root/REL
    if p.is_symlink() or not p.resolve().is_relative_to(root):raise BuildError('Unsafe renderer path')
    r=subprocess.run(['git','-C',str(root),'show',f'{PIN}:{REL}'],capture_output=True,timeout=30)
    if r.returncode:raise BuildError('Cannot read pinned renderer source')
    original=r.stdout;candidate=transform(original);actual=p.read_bytes()
    if actual not in (original,candidate):raise BuildError('Renderer contains other edits; refusing overwrite')
    desired=original if remove else candidate
    if actual!=desired:
        fd,tmp=tempfile.mkstemp(prefix='.fusion-gpu-',dir=p.parent)
        try:
            with os.fdopen(fd,'wb') as f:f.write(desired)
            if p.read_bytes()!=actual:raise BuildError('Renderer changed during preparation')
            os.chmod(tmp,p.stat().st_mode&0o777);os.replace(tmp,p)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    return {'status':'original_restored' if remove else 'opt_in_gpu_hook_installed','blob':blob_id(desired),'default_enabled':False,'apple_compile_verified':False,'gameplay_verified':False}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('engine',type=Path);p.add_argument('--remove',action='store_true');a=p.parse_args()
    print(json.dumps(install(a.engine,a.remove),indent=2))
