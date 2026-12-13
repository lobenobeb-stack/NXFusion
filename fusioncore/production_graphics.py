"""Isolated, exact-revision production renderer overlay. No game data included."""
import contextlib
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

PIN = 'e8d2567d3dd701c332b00a2ec93dfd542aecb2df'
SOURCE = 'dm/gfx/tex/nvn_deswizzle.c'
HEADER = 'dm/gfx/tex/fusion_gob_row.h'
BLOB = 'ea2f624c12223aab7bdbc3d5a08196f91a0c9e3b'
START = b'static inline void move_bl_row('
END = b'\nuint64_t nvn_bl_offset('
REPLACEMENT = b'''#include "fusion_gob_row.h"
static inline void move_bl_row(uint8_t *bl, uint8_t *lin, uint32_t bytes, uint64_t block, const uint16_t x[4], int to_linear) {
    fusion_gob_row(bl, lin, bytes, block, x, to_linear);
}
'''
ROWS = b'        for (uint32_t y = 0; y < rows; y++) {'
UNPACK = b'''        if (to_linear) {
            for (uint32_t y = 0; y < rows; ) {
                const uint32_t n = rows - y < 8 ? rows - y : 8;
                const uint64_t offset = (uint64_t)(y >> (3 + th)) * gobs_x * block +
                                        (uint64_t)((y / 8) & (bh - 1)) * 512;
                fusion_gob_unpack(bl + zb + offset, lin + ((size_t)z * rows + y) * pitch,
                                  row_bytes, pitch, block, n, gob->x, gob->y);
                y += n;
            }
            continue;
        }
'''


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.STDOUT).decode().strip()


def blob_id(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def patch_source(raw, *, expected=BLOB):
    if blob_id(raw) != expected or raw.count(START) != 1 or raw.count(END) != 1:
        raise ValueError('Production texture source differs from the reviewed upstream blob')
    start=raw.index(START); end=raw.index(END)
    if end<=start or b'fusion_gob_row.h' in raw:
        raise ValueError('Unexpected texture source layout')
    move, sep, rest = raw[end:].partition(b'\nint nvn_deswizzle(')
    if not sep or move.count(ROWS) != 1:
        raise ValueError('Unexpected texture copy loop')
    return raw[:start]+REPLACEMENT+move.replace(ROWS, UNPACK+ROWS)+sep+rest


def header_bytes():
    return (Path(__file__).resolve().parent.parent/'native/fusion_gob_row.h').read_bytes()


def variant(env=None):
    """Use baseline by default locally; select fusion for an A/B comparison."""
    mode=(os.environ if env is None else env).get('NXFUSION_TEXTURE_ENGINE','baseline')
    if mode not in ('baseline','fusion'):
        raise ValueError('NXFUSION_TEXTURE_ENGINE must be baseline or fusion')
    return {'mode':mode,'pin':PIN,'source_blob':BLOB,'header_sha256':hashlib.sha256(header_bytes()).hexdigest() if mode=='fusion' else None,
            'overlay_sha256':hashlib.sha256(REPLACEMENT + UNPACK).hexdigest() if mode=='fusion' else None}


def install(root, *, expected=BLOB):
    """Call only in an isolated checkout; validate before any write."""
    root=Path(root).resolve(strict=True)
    source=root/SOURCE; header=root/HEADER
    if source.is_symlink() or not source.is_file() or header.exists() or header.is_symlink():
        raise ValueError('Unexpected renderer checkout layout')
    raw=source.read_bytes(); new=patch_source(raw,expected=expected); h=header_bytes()
    with header.open('xb') as f:f.write(h)
    try:source.write_bytes(new)
    except BaseException:
        header.unlink(missing_ok=True);raise
    return {'original_blob':blob_id(raw),'patched_blob':blob_id(new),'header_sha256':hashlib.sha256(h).hexdigest()}


@contextlib.contextmanager
def engine(root, job, selected, report, log=print, *, pin=PIN, expected=BLOB):
    """Clone actual build source into a disposable checkout; canonical pin stays clean.
    Preserve P3R's reviewed tracked/untracked overlay by copying only its two files.
    """
    root=Path(root).resolve(strict=True); job=Path(job).resolve(strict=True)
    if git(root,'rev-parse','HEAD')!=pin:raise ValueError('Unexpected production renderer pin')
    report['production_graphics']=dict(selected,gameplay_verified=False)
    if selected['mode']=='baseline':
        yield root
        return
    if selected['mode']!='fusion':raise ValueError('Unknown renderer variant')
    # The caller's P3R overlay is isolated already; verify exactly its expected two changes.
    p3r=bool(report.get('p3r_compatibility'))
    allowed={' M dm/tools/patch_nso.py','?? dm/tools/fusion_p3r_gate.py'} if p3r else set()
    dirty=subprocess.check_output(['git','-C',str(root),'status','--porcelain','--untracked-files=all'],text=True).splitlines()
    # A canonical checkout can contain generated, ignored or untracked files; only tracked changes matter.
    tracked={line for line in dirty if not line.startswith('?? ')}
    if tracked!=({ ' M dm/tools/patch_nso.py'} if p3r else set()):raise ValueError('Unexpected tracked engine changes')
    if p3r and not allowed.issubset(set(dirty)):raise ValueError('Missing P3R overlay')
    with tempfile.TemporaryDirectory(prefix='fusion-production-',dir=job) as d:
        clone=Path(d)/'engine'
        subprocess.run(['git','clone','--quiet','--shared','--no-checkout',str(root),str(clone)],check=True)
        git(clone,'config','core.autocrlf','false');git(clone,'checkout','--detach',pin)
        if p3r:
            for rel in ('dm/tools/patch_nso.py','dm/tools/fusion_p3r_gate.py'):
                src=root/rel;dst=clone/rel
                if src.is_symlink() or not src.is_file():raise ValueError('Invalid P3R overlay file')
                dst.write_bytes(src.read_bytes())
        evidence=install(clone,expected=expected)
        report['production_graphics'].update(evidence,source_overlay_applied=True)
        log('[NXFusion] Production NVN/NVN2 CPU texture-row overlay active; gameplay not verified')
        yield clone
