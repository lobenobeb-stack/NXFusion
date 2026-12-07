"""Local package metadata and exact input identity; never extract game code or upload files."""
import hashlib
import re
import zipfile
from pathlib import Path

FORMATS = ('zip','nsp','xci','nsz','xcz','nx','nup')
MAX_ART = 8 * 1024 * 1024

def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def inspect_source(path):
    p = Path(path).expanduser().resolve(strict=True)
    fmt = p.suffix.lower().lstrip('.')
    if not p.is_file() or fmt not in FORMATS or not p.stat().st_size:
        raise ValueError('Choose a non-empty NSP, XCI, NUP, NX or game ZIP file.')
    if fmt == 'zip' and not zipfile.is_zipfile(p):
        raise ValueError('Invalid ZIP archive')
    ids = set(re.findall(r'(?i)(?<![0-9a-f])(?:0100|0400)[0-9a-f]{12}(?![0-9a-f])', p.stem))
    title = next(iter(ids)).upper() if len(ids)==1 else ''
    name = re.sub(r'\s*\[(?:[0-9a-fA-F]{16}|v\d+)\]', '', p.stem).strip() or p.stem
    cover = ''
    for ext in ('.png','.jpg','.jpeg','.webp'):
        candidate = p.with_suffix(ext)
        if candidate.is_file() and candidate.stat().st_size <= MAX_ART:
            cover = str(candidate); break
    return dict(path=str(p), name=name[:120], kind=fmt, title_id=title, version='', cover=cover, verified=False, chip='', engine='', added=0, source=True)

def embedded_icon(path):
    """Prefer standalone app icons; bounded reads, no archive extraction."""
    with zipfile.ZipFile(path) as z:
        candidates = [i for i in z.infolist() if re.fullmatch(r'Payload/[^/]+\.app/[^/]+\.(?:png|jpe?g)', i.filename, re.I) and re.search(r'icon', Path(i.filename).name, re.I) and 0 < i.file_size <= MAX_ART]
        candidates.sort(key=lambda i: i.file_size, reverse=True)
        if candidates: return z.read(candidates[0])
    return None

def check_expected_input(path, expected):
    if expected and (not re.fullmatch(r'[0-9a-f]{64}', expected) or file_sha256(path) != expected):
        raise ValueError('Private game download does not match the selected local file. Update GAME_ARCHIVE_URL to the exact selected package.')
