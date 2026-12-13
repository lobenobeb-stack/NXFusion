"""Install an already signed iOS device app using Apple's supported tooling.

No automatic signing, entitlement changes, credentials, untrusted extraction,
device discovery by guessing, or game-play claim.
"""
import plistlib, re, subprocess, sys
from pathlib import Path
from .build import BuildError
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
    if details.returncode or not re.search(r'^TeamIdentifier=[A-Za-z0-9]+$',details.stderr,re.M) or 'Signature=adhoc' in details.stderr:
        raise BuildError('App does not have a recognized development or distribution signature.')
    log('[Install] Sending signed app to the explicitly selected device using Xcode')
    result=run(['/usr/bin/xcrun','devicectl','device','install','app','--device',device,str(app)],7200)
    if result.returncode:
        # Avoid copying device identifiers and raw signing diagnostics into logs.
        raise BuildError('Xcode rejected installation. Check pairing, provisioning, available space and Device Hub diagnostics.')
    log('[Install] Apple installation command succeeded; no launch or gameplay test performed.')
    return {'bundle_id':bundle,'installation_command_succeeded':True,'gameplay_verified':False}
