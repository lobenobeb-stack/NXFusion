"""NXFusion's managed overlay and local build provenance layer."""
import hashlib
import json
import os
import tempfile
from pathlib import Path, PurePosixPath

import apply as overlay_apply
from mac_build import PIN, app_executable

RESOURCE_ROOT = Path(__file__).resolve().parent


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def overlay_manifest():
    root = RESOURCE_ROOT
    m = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if m.get('upstream_commit') != PIN or not isinstance(m.get('files'), dict) or not m['files']:
        raise ValueError('NXFusion runtime overlay manifest does not match the Mac engine pin.')
    base = (root / 'overlay').resolve()
    for name, spec in m['files'].items():
        p = PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or p.as_posix() != name:
            raise ValueError('Invalid overlay path.')
        file = base / name
        if not file.is_file() or not file.resolve().is_relative_to(base) or digest(file) != spec['new']:
            raise ValueError(f'NXFusion runtime payload integrity failure: {name}')
    return m


def prepare_mac_overlay(engine):
    """Only apply to the managed, exact-pinned Mac checkout; verify every patched file."""
    m = overlay_manifest()
    engine = Path(engine).resolve(strict=True)
    for name in m['files']:
        dst = engine / name
        if dst.is_symlink() or not dst.resolve().is_relative_to(engine):
            raise ValueError(f'Unsafe engine overlay destination: {name}')
    changed = overlay_apply.apply(engine)
    verify_mac_overlay(engine)
    return changed


def verify_mac_overlay(engine):
    m = overlay_manifest()
    engine = Path(engine).resolve(strict=True)
    for name, spec in m['files'].items():
        dst = engine / name
        if not dst.is_file() or dst.is_symlink() or not dst.resolve().is_relative_to(engine) or digest(dst) != spec['new']:
            raise ValueError(f'NXFusion runtime overlay mismatch: {name}. Run local engine setup again.')
    return len(m['files'])


def write_receipt(output, system, target, checkout_pin, overlay_count):
    """Local output evidence, not a playtest or attestation of third-party toolchain integrity."""
    output = Path(output)
    file = output if target == 'ios' else app_executable(output)
    record = dict(schema=1, application='NXFusion', host=system, target=target,
                  backend=('NX2Apple Windows adapter' if system == 'windows' else 'nxnative'),
                  checkout_revision=checkout_pin, nxfusion_overlay_files_verified=overlay_count,
                  output_name=output.name, hashed_component=('IPA' if target == 'ios' else 'Mac main executable'),
                  sha256=digest(file), component_bytes=file.stat().st_size,
                  gameplay_verified=False)
    dest = output.parent / 'local-build-report.json'
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=dest.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(record, f, indent=2)
        f.write('\n')
    try:
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest
