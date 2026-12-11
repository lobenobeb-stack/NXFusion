"""Independent linear LDR decode verification using a user-selected Arm astcenc.
No success claim based on ASTC headers alone. No tools downloaded or executed implicitly.
"""
from pathlib import Path
import subprocess
import tempfile
from PIL import Image
from .texture import decode, validate_astc


def compare(reference, candidate, limit):
    if not reference or len(reference) != len(candidate) or len(reference) % 4 or not 0 <= limit <= 255:
        raise ValueError('Invalid RGBA comparison or error limit')
    totals = [0]*4
    maximum = [0]*4
    for i, (a, b) in enumerate(zip(reference, candidate)):
        err = abs(a-b); c = i % 4
        totals[c] += err; maximum[c] = max(maximum[c], err)
    return {'max_channel_error': maximum, 'mean_channel_error': [v/(len(reference)//4) for v in totals],
            'limit': limit, 'passed': max(maximum) <= limit}


def verify(bc, astc, width, height, fmt, decoder, limit=24):
    if fmt not in ('bc1', 'bc2', 'bc3') or not 1 <= width <= 8192 or not 1 <= height <= 8192 or width*height > 16777216 or not 0 <= limit <= 255:
        raise ValueError('Only bounded linear BC1–BC3 color textures are supported')
    validate_astc(astc, width, height)
    reference = decode(bc, width, height, fmt)
    exe = Path(decoder).absolute()
    if not exe.is_file():
        raise ValueError('Select an installed trusted Arm astcenc executable')
    with tempfile.TemporaryDirectory() as d:
        source, out = Path(d)/'input.astc', Path(d)/'decoded.png'
        source.write_bytes(astc)
        try:
            result = subprocess.run([str(exe), '-dl', str(source), str(out)], capture_output=True, timeout=120)
        except subprocess.TimeoutExpired as e:
            raise ValueError('ASTC decode timed out') from e
        if result.returncode or not out.is_file():
            raise ValueError('Independent ASTC decoder failed: '+result.stderr.decode('utf-8','replace')[-1000:])
        with Image.open(out) as img:
            if img.size != (width, height) or img.format != 'PNG':
                raise ValueError('Independent decoder output dimensions/format mismatch')
            candidate = img.convert('RGBA').tobytes()
    return dict(compare(reference, candidate, limit), decoder='explicit astcenc -dl executable', width=width, height=height,
                scope='linear RGBA channel comparison, not GPU/device validation')


def verify_mesa(bc, astc, width, height, fmt, limit=24):
    """Independent CPU readback on Linux, no Arm binary required."""
    from .mesa_astc import decode as decode_mesa
    if fmt not in ('bc1','bc2','bc3') or not 1 <= width <= 8192 or not 1 <= height <= 8192 or width*height > 16777216 or not 0 <= limit <= 255:
        raise ValueError('Only bounded linear BC1–BC3 color textures are supported')
    validate_astc(astc,width,height)
    reference=decode(bc,width,height,fmt)
    candidate,backend=decode_mesa(astc)
    return dict(compare(reference,candidate,limit),decoder=backend,width=width,height=height,
                scope='Mesa software OpenGL linear RGBA readback, not GPU/device validation')
