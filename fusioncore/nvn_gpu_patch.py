"""Exact-source opt-in NVN packaged-texture GPU hook. No default activation."""
import hashlib, json, os, subprocess, tempfile
from pathlib import Path
from .build import BuildError
from .renderer_audit import PIN, BLOBS, blob_id
REL='dm/gfx/nvn/nvn_mtl.m'
ANCHOR='static id<MTLTexture> pkg_upload_(const tex_t *t, uint64_t *stamp, id<MTLTexture> reuse, MTLTextureUsage keep) {'
CALL='bc_soft_decode(bcs, raw + zi * pitch * rows, pitch, w, h, (uint8_t *)stg.contents + off + zi * dpitch * drows, dpitch);'
LEVEL_SIZE = ('total += bcs ? (size_t)((w + 3) / 4) * 4 * obpp * bc_soft_rows(bcs, h) * z * layers '
              ': (size_t)((w + bw - 1) / bw) * bpb * ((h + bh - 1) / bh) * z * layers;')
CHECK_LEVEL = '''if (bw <= 0 || bh <= 0 || bpb <= 0 || (bcs && obpp <= 0)) return nil;
        const size_t row_bytes = bcs ? ((size_t)w + 3) / 4 * 4 * obpp : ((size_t)w + bw - 1) / bw * bpb;
        const size_t row_count = bcs ? bc_soft_rows(bcs, h) : ((size_t)h + bh - 1) / bh;
        if (!fusion_upload_size(&total, row_bytes, row_count, z, layers)) return nil;'''
SPARSE_ABORT = 'MDIE("sparse texture copy of %llu bytes failed", (unsigned long long)t->L.size);'
STAGING = 'id<MTLBuffer> stg = [g_dev newBufferWithLength:total ? total : 16 options:MTLResourceStorageModeShared];'
KEEP_STAGING = 'res_add(stg); [g_up_keep addObject:stg];'
RAW_SIZE = 'need = pitch * rows * z;'
RAW_ABORT = 'MDIE("BC decode buffer of %zu bytes failed", need);'
DESWIZZLE_FAILURE = 'RED_ONCE(9, "deswizzle failed format %#x target %d", t->d.format, t->d.target); break;'
FINISH = 'free(raw);\n    free(part);\n    up_flush();\n    return mt;'
ROLLBACK = '''fusion_upload_failed:
    g_nup_blits = fusion_first_blit;
    free(raw);
    free(part);
    up_flush();
    MLOG("NXFusion: rejected incomplete packaged texture upload");
    return nil;'''
GUARD_STAGING = '''if (!stg || !stg.contents || stg.length < total) {
        MLOG("NXFusion: packaged texture staging allocation failed (%zu bytes)", total);
        free(part);
        up_flush();
        return nil;
    }
    '''
NATIVE=Path(__file__).resolve().parent.parent/'native'

# Only migrate byte-exact installs of 0.62 and the initial strip hook.
LEGACY_SHA256 = 'f2f46a4a241740672f2a72c73d6c192b8c2458717515066bae9221d3c6fa617e'
STRIP_SHA256 = '2e0a42bef78c81ea2f00a8b63b384e1c9aca14161abe2f6c7c08b3f44f35be6b'
SDK_GUARD_SHA256 = 'd61818b3bf77ca3c086a2e505a1c36306515d549f5c38ebb0c2d87f8a49cb98a'


def legacy_hook(data):
    return hashlib.sha256(data).hexdigest() in (LEGACY_SHA256, STRIP_SHA256, SDK_GUARD_SHA256)


def guard_metalfx_offsets(text):
    # @available checks the running OS. SDK 26 headers do not declare the
    # offset properties at all. Keep the renderer's origin fallback and warning
    # when either the SDK or OS is too old for these properties.
    sdk = '#if __MAC_OS_X_VERSION_MAX_ALLOWED >= 270000 || __IPHONE_OS_VERSION_MAX_ALLOWED >= 270000'
    available = 'if (@available(macOS 27.0, iOS 27.0, *))'
    warning = '    ' + available + ' {} else '
    start = '        ' + available + ' {'
    end = '        sc.motionVectorScaleX = a.mv[0];'
    if any(text.count(anchor) != 1 for anchor in (warning, start, end)):
        raise BuildError('MetalFX offset anchors changed')
    pre, offsets = text.split(start)
    block, tail = offsets.split(end)
    if 'sc.colorContentOffsetX' not in block or 'sc.outputOffsetY' not in block:
        raise BuildError('MetalFX offset block changed')
    pre = pre.replace(warning, sdk + '\n' + warning.rstrip() + '\n#endif\n    ')
    return pre + sdk + '\n' + start + block + '#endif\n' + end + tail


def transform(original):
    if blob_id(original)!=BLOBS[REL]:raise BuildError('GPU hook requires exact reviewed renderer blob')
    s=original.decode('utf-8')
    if s.count(ANCHOR) != 1 or s.count(CALL) != 1:
        raise BuildError('GPU hook anchors changed')
    before, body = s.split(ANCHOR)
    body, end, after = body.partition(FINISH)
    if not end or body.count(DESWIZZLE_FAILURE) != 2:
        raise BuildError('Packaged upload boundaries changed')
    # A late command failure must run the original decoder on the whole slice
    # before the renderer can submit its blit. Do not modify dynamic copies.
    args = CALL[len('bc_soft_decode('):-2]
    guarded = (f'if (!fusion_gpu_bc_upload({args}, pitch * rows, dpitch * drows) &&\n'
               f'                        {CALL[:-1]} != 0) goto fusion_upload_failed;')
    # CPU blits are queued until up_flush(). Only discard this texture's
    # entries if an allocation, deswizzle or software decode fails mid-chain.
    replacements = (
        (LEVEL_SIZE, CHECK_LEVEL),
        (SPARSE_ABORT, '{ MLOG("NXFusion: sparse texture allocation failed"); return nil; }'),
        (STAGING, 'id<MTLBuffer> stg = total && total <= g_dev.maxBufferLength ? '
                  '[g_dev newBufferWithLength:total options:MTLResourceStorageModeShared] : nil;'),
        (KEEP_STAGING, GUARD_STAGING + KEEP_STAGING + '\n    const int fusion_first_blit = g_nup_blits;'),
        (RAW_SIZE, 'need = 0;\n            if (!fusion_upload_size(&need, pitch, rows, z, 1)) goto fusion_upload_failed;'),
        (RAW_ABORT, 'goto fusion_upload_failed;'),
        (CALL, guarded),
    )
    for anchor, replacement in replacements:
        if body.count(anchor) != 1:
            raise BuildError('Packaged upload anchor changed: ' + anchor)
        body = body.replace(anchor, replacement)
    body = body.replace(DESWIZZLE_FAILURE, DESWIZZLE_FAILURE.replace('break;', 'goto fusion_upload_failed;'))
    finish = 'if (off != total) goto fusion_upload_failed;\n    ' + FINISH + '\n' + ROLLBACK
    return (before + '#import <dispatch/dispatch.h>\n' + hook_source() + '\n' +
            ANCHOR + body + finish + guard_metalfx_offsets(after)).encode('utf-8')


def shader_source():
    shader=(NATIVE/'astc_fast.metal').read_text(encoding='utf-8')
    # The upstream CPU decoder rounds BC interpolation; match it in the
    # embedded kernel rather than changing the separate NXFusion GPU tests.
    edits={'(2*x+y)/3':'(2*x+y+1)/3','(x+2*y)/3':'(x+2*y+1)/3','(x+y)/2':'(x+y+1)/2','((8-ai)*aa+(ai-1)*ab)/7':'((8-ai)*aa+(ai-1)*ab+3)/7','((6-ai)*aa+(ai-1)*ab)/5':'((6-ai)*aa+(ai-1)*ab+2)/5'}
    for a,b in edits.items():
        if shader.count(a)!=1:raise BuildError('GPU shader anchor changed: '+a)
        shader=shader.replace(a,b)
    return '\n'.join((shader, (NATIVE / 'nvn_bc7.hpp').read_text(encoding='utf-8'),
                      (NATIVE / 'nvn_bc7.metal').read_text(encoding='utf-8')))


def hook_source():
    shader = shader_source()
    # Adjacent Objective-C string literals form one NSString constant.
    literal='@'+ '\n'.join(json.dumps(line+'\n',ensure_ascii=True) for line in shader.splitlines())
    helper=(NATIVE/'nvn_gpu_hook.inc').read_text(encoding='utf-8').replace('FUSION_SHADER_SOURCE',literal)
    return '\n'.join(((NATIVE / 'bc_strip.h').read_text(encoding='utf-8'),
                      (NATIVE / 'metal_bc_dispatch.h').read_text(encoding='utf-8'), helper))


def install(root,remove=False):
    from .windows_build import status
    root=Path(root).resolve();status(root);p=root/REL
    if p.is_symlink() or not p.resolve().is_relative_to(root):raise BuildError('Unsafe renderer path')
    r=subprocess.run(['git','-C',str(root),'show',f'{PIN}:{REL}'],capture_output=True,timeout=30)
    if r.returncode:raise BuildError('Cannot read pinned renderer source')
    original=r.stdout;candidate=transform(original);actual=p.read_bytes()
    if actual not in (original,candidate) and not legacy_hook(actual):raise BuildError('Renderer contains other edits; refusing overwrite')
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
