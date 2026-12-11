"""Run the explicitly chosen native experimental linear ASTC encoder."""
from pathlib import Path
import subprocess
from .texture import FORMATS, validate_astc


def transcode(data, width, height, fmt, encoder, out, max_error=24):
    if fmt not in ('bc1', 'bc2', 'bc3') or not 1 <= width <= 8192 or not 1 <= height <= 8192 or width*height > 16777216:
        raise ValueError('Only bounded linear BC1–BC3 color textures supported')
    if not 0 <= max_error <= 255 or len(data) != ((width+3)//4)*((height+3)//4)*FORMATS[fmt]:
        raise ValueError('Invalid error limit or input length')
    encoder, out = Path(encoder).absolute(), Path(out)
    if not encoder.is_file() or out.exists():
        raise ValueError('Choose an installed trusted encoder and a new output path')
    try:
        r = subprocess.run([str(encoder), fmt, str(width), str(height), str(max_error)], input=data, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired as e:
        raise ValueError('Native encoder timed out') from e
    detail = r.stderr.decode('utf-8', 'replace')[-1000:]
    if r.returncode:
        raise ValueError('Native encoder rejected input: '+detail)
    validate_astc(r.stdout, width, height)
    with out.open('xb') as f:
        f.write(r.stdout)
    return detail.strip()
