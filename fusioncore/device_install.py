"""Install an already signed iOS device app using Apple's supported tooling.

No automatic signing, entitlement changes, credentials, untrusted extraction,
device discovery by guessing, or game-play claim.
"""
import plistlib, re, subprocess, sys
from pathlib import Path
from .build import BuildError, validate_probe
from .mac077 import inspect_macho

def validate_app(app):
    app=Path(app).resolve(strict=True)
    meta=app/'Info.plist'
    if app.suffix.lower()!='.app' or not app.is_dir() or meta.is_symlink() or not meta.is_file() or meta.stat().st_size>1024*1024:
        raise BuildError('Select an extracted iOS device .app bundle, not an IPA or Mac app.')
    try:info=plistlib.loads(meta.read_bytes())
    except (ValueError,plistlib.InvalidFileException):raise BuildError('Invalid app metadata.') from None
    if not isinstance(info,dict):raise BuildError('Invalid app metadata.')
    exe=info.get('CFBundleExecutable')
    bundle=info.get('CFBundleIdentifier')
    if not isinstance(exe,str) or not re.fullmatch(r'[A-Za-z0-9_. -]{1,255}',exe) or exe in ('.','..'):
        raise BuildError('Invalid app executable name.')
    if not isinstance(bundle,str) or not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+',bundle) or len(bundle)>255:
        raise BuildError('Invalid app bundle identifier.')
    binary=app/exe
    if binary.is_symlink() or not binary.is_file() or not binary.resolve().is_relative_to(app):
        raise BuildError('App executable missing.')
    inspect_macho(binary,2)
    probe = app / "Frameworks/DmGameProbe.framework"
    if probe.exists() or probe.is_symlink() or (app / "ExportedGame/manifest.tsv").exists():
        meta, binary = probe / "Info.plist", probe / "DmGameProbe"
        if (any(p.is_symlink() for p in (probe.parent, probe, meta, binary))
                or not meta.is_file() or not binary.is_file() or meta.stat().st_size > 1024*1024):
            raise BuildError("Missing or unsafe embedded game framework.")
        with binary.open("rb") as stream:
            validate_probe(meta.read_bytes(), stream)
    return app,bundle

def install(app,device,log=print):
    if sys.platform!='darwin':raise BuildError('Apple device installation requires macOS and Xcode.')
    device=device.strip()
    if not re.fullmatch(r'[A-Fa-f0-9][A-Fa-f0-9-]{15,79}',device):
        raise BuildError('Enter the paired device identifier from Xcode.')
    app,bundle=validate_app(app)
    def run(args,timeout):
        try:return subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                                  encoding='utf-8',errors='replace',timeout=timeout)
        except (OSError,subprocess.TimeoutExpired):raise BuildError('Apple device tool unavailable or timed out; check Xcode and device connection.') from None
    log('[Install] Checking existing app signature')
    signature=run(['/usr/bin/codesign','--verify','--deep','--strict',str(app)],1800)
    if signature.returncode:raise BuildError('App signature validation failed. Sign the app with your authorized Xcode team first.')
    details=run(['/usr/bin/codesign','-d','--verbose=4',str(app)],120)
    def signing_team(result):
        match = re.search(r'^TeamIdentifier=([A-Za-z0-9]+)$', result.stderr, re.M)
        if result.returncode or not match or 'Signature=adhoc' in result.stderr:
            raise BuildError('Expected an Apple team signature on the app and embedded code.')
        return match.group(1)

    team = signing_team(details)
    probe = app / "Frameworks/DmGameProbe.framework"
    if probe.is_dir():
        result = run(['/usr/bin/codesign', '-d', '--verbose=4', str(probe)], 120)
        if signing_team(result) != team:
            raise BuildError("DmGameProbe and the player must be signed by the same Apple team.")
    log('[Install] Sending signed app to the explicitly selected device using Xcode')
    result=run(['/usr/bin/xcrun','devicectl','device','install','app','--device',device,str(app)],7200)
    if result.returncode:
        # Avoid copying device identifiers and raw signing diagnostics into logs.
        raise BuildError('Xcode rejected installation. Check pairing, provisioning, available space and Device Hub diagnostics.')
    log('[Install] Apple installation command succeeded; no launch or gameplay test performed.')
    return {'bundle_id':bundle,'installation_command_succeeded':True,'gameplay_verified':False}
