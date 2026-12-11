"""Explicit opt-in to attributed, pinned upstream-derived game compilation.
The independent engine does not import or call this module by default.
"""
from pathlib import Path
import platform, sys
from . import windows_build, engine
from .build import BuildError, fork_build
from .game_compat import profile, audit
from .auto_input import detect


def backend(os_name=None, machine=None):
    os_name = sys.platform if os_name is None else os_name
    machine = platform.machine() if machine is None else machine
    if os_name == 'win32':
        return windows_build.PIN, windows_build.setup, windows_build.status
    if os_name == 'darwin' and machine.lower() == 'arm64':
        return engine.PIN, engine.setup, engine.status
    raise BuildError('Managed upstream builds require Windows or Apple Silicon macOS.')


def managed_runtime(base, log=print):
    pin, setup, status = backend()
    root = Path(base).resolve() / 'upstream-runtimes' / pin
    if not root.exists():
        log('[Upstream] First use: fetching attributed, pinned source. No game data is uploaded.')
        setup(root, log=log)
    info = status(root)
    if info['head'] != pin or info['dirty']:
        raise BuildError('Managed source differs from the reviewed revision. Keep your modifications separately; no files were overwritten.')
    return root


def registered_version(root, title, version):
    p = profile(root, title)
    if not p or not p['builds']:
        raise BuildError(f'{title.upper()} has no registered build in this pinned runtime. A current upstream report is not proof that this backend supports it.')
    if version not in p['builds']:
        versions = ', '.join(f"{v} ({b['display']})" for v,b in p['builds'].items())
        raise BuildError(f'Update {version} is not registered for {p["name"]}. Registered updates: {versions}. Use your own matching game update.')
    return p


def build(base, source, title, version, out, log=print, *, source_sync=False):
    """Use own unencrypted NUP or complete dump only. No key or game download."""
    log('[1/5] Detecting game identity and available updates locally')
    detected=detect(source,title,version)
    source=detected['source'];title=detected['title'];out=Path(out).resolve()
    if source.is_dir() and out.is_relative_to(source):raise BuildError('Choose output outside game input.')
    log(f"[Input] {title} — candidate versions (declared RomFS): {', '.join(detected['versions'])}")
    log('[2/5] Preparing managed runtime (first use may need a source download)')
    if source_sync:
        if sys.platform != "win32":raise BuildError("Experimental source sync is only for Windows.")
        from .source_sync import prepare
        root=prepare(base,log)
    else:root=managed_runtime(base,log)
    if not version or version.strip().lower()=='auto':
        p0=profile(root,title)
        if not p0 or not p0['builds']:
            extra=' Persona 3 Reload Switch 2: the Mac upstream profile is not a verified Windows/iOS port.' if title=='040091C0232EE000' else ''
            raise BuildError(f'{title} has no registered build in this pinned runtime.'+extra)
        matches=[v for v in detected['versions'] if v in p0['builds']]
        if not matches:raise BuildError('No candidate input update matches the installed profile. Available: '+', '.join(detected['versions'])+'; registered: '+', '.join(p0['builds']))
        version=p0['recommended'] if p0['recommended'] in matches else matches[0]
        log(f'[Auto] Selected registered update {version}; no files were changed.')
    else:version=detected['version']
    log('[3/5] Checking registered profile and executable identity')
    p=registered_version(root,title,version)
    rec=audit(root,source,title,version)
    if rec['blockers']:raise BuildError('; '.join(rec['blockers']))
    log(f"[Profile] {p['name']} / {version} ({p['builds'][version]['display']}) — registered, not device-verified.")
    for warning in rec['warnings']:log('[Profile] '+warning)
    log('[4/5] Running native toolchain and game compiler; see compiler output below')
    if sys.platform=='win32':
        # Preserve the actual Windows preflight, integrity checks and toolchain requirements.
        job=windows_build.build(root,source,title,version,out,workers=1,experimental=False,log=log)
    else:job=fork_build(root,source,title,version,out,log=log)
    log('[5/5] Build finished; IPA structure verified, gameplay untested')
    return job
