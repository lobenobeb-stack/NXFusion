"""Guided Windows setup. Apple binaries are user-supplied; no credentials or keys."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from . import next_windows as n
from .build import BuildError, dump_json

APPLE_DOWNLOADS = 'https://developer.apple.com/metal/tools/'
APPLE_SDK = 'https://developer.apple.com/download/all/'

# Runs in the reviewed Windows adapter's environment. The adapter validates archive
# paths and quotas and stages installation before publishing the imported folder.
IMPORT_METAL = r'''
import sys
from pathlib import Path
from nspb_qt.win import fetch
result = fetch.install_metal_from_zip(Path(sys.argv[1]), dest=Path(sys.argv[2]), log=lambda s: print(s, flush=True))
print('Imported Metal tools at', result, flush=True)
'''


def verify_folder(key, directory):
    p = Path(directory).expanduser().resolve(strict=True)
    if not p.is_dir(): raise BuildError('Select an installed tool folder.')
    if key == 'ios_sdk':
        if not p.name.lower().endswith('.sdk') or not any((p/f).is_file() for f in ('SDKSettings.json', 'SDKSettings.plist')):
            raise BuildError('Select the authorized iPhoneOS*.sdk directory itself.')
    elif key == 'metal_dir':
        if not any(all((p/s/f).is_file() for f in ('metal.exe','metallib.exe')) for s in ('','bin','ios/bin')):
            raise BuildError('Metal tools must contain metal.exe and metallib.exe.')
    else: raise BuildError('Unknown tool')
    return p


def save_config(slot, values):
    """Caller owns the engine slot lock. Validate all inputs before changing config."""
    verified = {k:str(verify_folder(k,v)) for k,v in values.items()}
    path = slot/'toolchain.json'
    current = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    if not isinstance(current,dict): raise BuildError('Invalid toolchain configuration; no changes made.')
    updated = dict(current, **verified)
    tmp = path.with_suffix('.setup-tmp')
    try:
        dump_json(tmp, updated); os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)
    return updated


def import_metal(slot, checkout, python, env, source, log):
    source = Path(source).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() != '.zip':
        raise BuildError('Select the official Metal Developer Tools for Windows ZIP.')
    # Unique destination preserves every previous authorized tool installation.
    parent = slot/'apple-imports'; parent.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix='metal-',dir=parent))/'tools'
    n.checked([python,'-u','-c',IMPORT_METAL,source,dest],checkout/'frontend-qt',env,log)
    return verify_folder('metal_dir',dest)


def setup(base, *, metal_zip=None, sdk=None, log=print):
    if sys.platform!='win32': raise BuildError('Windows dependency setup requires Windows.')
    if not shutil.which('git'): raise BuildError('Git is missing. Close Studio and restart NXFusion to use its Git installer prompt.')
    # Validate explicit inputs first. No silent scan/execution of downloaded binaries.
    if sdk: sdk=verify_folder('ios_sdk',sdk)
    if metal_zip:
        metal_zip=Path(metal_zip).resolve(strict=True)
        if not metal_zip.is_file() or metal_zip.suffix.lower()!='.zip':raise BuildError('Select a Metal ZIP downloaded from Apple.')
    base=Path(base).resolve()
    jobs=base/'tool-setup-history';jobs.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='setup-',dir=jobs)); report={'schema':1,'status':'started','adapter_pin':n.PIN,'gameplay_verified':False,'apple_tools_bundled':False}
    with (job/'setup.log').open('w',encoding='utf-8',buffering=1) as f:
        def emit(s):
            s=str(s);f.write(s+'\n');f.flush();log(s)
        try:
            slot,_,_=n.locations(base)
            with n.lock(slot):
                emit('[Setup] Preparing the pinned engine and its Python environment.')
                slot,checkout,python,root,env=n.prepare(base,emit)
                values={}
                if sdk:values['ios_sdk']=sdk
                if metal_zip:values['metal_dir']=import_metal(slot,checkout,python,env,metal_zip,emit)
                if values:
                    from .windows_tool_preferences import remember
                    save_config(slot,values)
                    remember(base,{k:str(v) for k,v in values.items()},verify_folder)
                emit('[Setup] Installing missing supported Windows dependencies; probing existing SDK and Metal.')
                report['checks']=n.preflight(checkout,python,env,emit)
                report['status']='toolchain_preflight_passed'
                emit('[Ready] Real compile, link and Metal probes passed. Gameplay not tested.')
        except Exception as e:
            report['status']='failed';report['error']=str(e)
            emit('[Setup stopped] '+str(e))
            emit('If Apple tools are missing: use Apple downloads, Import Metal ZIP, and Select SDK, then retry Setup all tools.')
            raise BuildError(f'{e}. Setup report: {job}') from e
        finally:dump_json(job/'setup-report.json',report)
    return job
