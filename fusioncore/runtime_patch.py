"""Opt-in exact-source CPU ASTC improvement for the reviewed Windows renderer.
Does not replace NVN, enable unsupported hardware, or implement GPU ASTC.
"""
import os, tempfile
from pathlib import Path
from .build import BuildError
from .renderer_audit import BLOBS, blob_id

REL='dm/gfx/tex/bc_soft.c'
LEGACY_MARK='/* NXFusion 0.58: final-pass peak-error selection */'
MARK='/* NXFusion 0.60: LDR-accurate final-pass peak-error selection */'
# Apply only after the original block's endpoint fitting. First pass and
# endpoint refinement remain unchanged, and the previous final weight is a
# candidate, so the predicted peak error cannot increase for these endpoints.
OLD='            wi[i] = (uint8_t)best;'
LEGACY_NEW='''            /* NXFusion 0.58: final-pass peak-error selection */
            if (pass) {
                unsigned best_peak = 256, best_sum = 0xffffffffu;
                for (int k = 0; k < nl; ++k) {
                    unsigned peak = 0, sum = 0;
                    for (int c = 0; c < nc; ++c) {
                        int v = ((64 - W[k]) * e[0][c] + W[k] * e[1][c] + 32) >> 6;
                        int delta = (int)px[i * 4 + c] - v;
                        unsigned err = (unsigned)(delta < 0 ? -delta : delta);
                        if (err > peak) peak = err;
                        sum += err * err;
                    }
                    if (peak < best_peak || (peak == best_peak && sum < best_sum)) {
                        best = k; best_peak = peak; best_sum = sum;
                    }
                }
            }
            wi[i] = (uint8_t)best;'''

NEW=LEGACY_NEW.replace(LEGACY_MARK,MARK).replace(
    '((64 - W[k]) * e[0][c] + W[k] * e[1][c] + 32) >> 6',
    '(((64 - W[k]) * e[0][c] * 257 + W[k] * e[1][c] * 257 + 32) >> 6) >> 8')

def transform(data, legacy=False):
    if blob_id(data)!=BLOBS[REL]:raise BuildError('Renderer file does not match the reviewed upstream blob; refusing patch.')
    text=data.decode('utf-8')
    if text.count(OLD)!=1 or MARK in text or 'for (int pass = 0; pass < 2; pass++)' not in text:
        raise BuildError('Expected ASTC fitting loop not unique; refusing patch.')
    return text.replace(OLD,LEGACY_NEW if legacy else NEW,1).encode('utf-8')

def install(root):
    from .windows_build import status
    from .engine import git
    root=Path(root).resolve();status(root)
    p=root/REL
    if p.is_symlink() or not p.resolve().is_relative_to(root):raise BuildError('Unsafe renderer path')
    # Reconstruct the exact original using the pinned Git object, not current
    # working-tree contents. Avoid subprocess text mode, which changes LF.
    import subprocess
    from .renderer_audit import PIN
    result=subprocess.run(['git','-C',str(root),'show',f'{PIN}:{REL}'],capture_output=True,check=False)
    if result.returncode:raise BuildError('Cannot read pinned renderer source')
    original=result.stdout;patched=transform(original);actual=p.read_bytes()
    if actual==patched:return {'status':'already_installed','path':str(p),'blob':blob_id(patched),'device_verified':False}
    if actual not in (original,transform(original,legacy=True)):raise BuildError('Renderer already modified; no files changed.')
    fd,temp=tempfile.mkstemp(prefix='.fusion-bc-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(patched)
        if p.read_bytes()!=actual:raise BuildError('Renderer changed during patch preparation')
        os.chmod(temp,p.stat().st_mode & 0o777);os.replace(temp,p)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    return {'status':'installed_experimental_cpu_astc','path':str(p),'blob':blob_id(patched),'device_verified':False}
