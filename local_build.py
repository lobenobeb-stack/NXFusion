"""Local build integration, using credited upstream engines (no cloud account)."""
import os
import json
import tempfile
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from mac_build import PIN, app_executable
from ipa_guard import check_ipa
import fusion_engine

WINDOWS_PIN = 'bb30093f6595aeec937241e0b63301a5bca9cd81'
WINDOWS_REPO = 'https://github.com/LNPANDY/NX2Apple.git'
MAC_REPO = 'https://github.com/seedds/nxnative.git'
# Separate checkout: do not apply the older overlay to this revision.
RECENT_MAC_PIN = 'ba97cd07c1fa52eec29a8476a1e49ef9a268e562'
RECENT_MAC_GAMES = {'0400F5802371E000': ('Elden Ring Tarnished Edition', '1.0.1'),
                    '040074F013262001': ('Xenoblade Chronicles 3 Switch 2 Edition', '3.0.0')}

def engine_pin(system, mode='fusion'):
    if mode not in ('fusion', 'recent-mac') or (mode == 'recent-mac' and system != 'mac'):
        raise ValueError('The newer game engine is available on Apple Silicon Mac only.')
    if mode == 'recent-mac': return RECENT_MAC_PIN
    return WINDOWS_PIN if system == 'windows' else PIN

def validate_target(system, target, mode='fusion'):
    engine_pin(system, mode)
    if target not in ('ios','mac-app') or (system=='windows' and target!='ios'):
        raise ValueError('Windows builds iPhone IPAs only; Mac apps require Apple Silicon.')
    if mode == 'recent-mac' and target != 'mac-app':
        raise ValueError('Newer game profiles are available here for Mac apps only. Choose This Mac (.app).')
PACKAGES = ['lz4', 'capstone>=5,<6', 'fonttools', 'nsz', 'zbic', 'backports.zstd; python_version < "3.14"']

def host():
    system = platform.system()
    if system == 'Windows': return 'windows'
    if system == 'Darwin' and platform.machine() == 'arm64': return 'mac'
    raise ValueError('Local builds require Windows or an Apple Silicon Mac.')

def paths(root, system, mode='fusion'):
    engine_pin(system, mode)
    root = Path(root).resolve()
    if mode == 'recent-mac':
        root = root / ('recent-' + RECENT_MAC_PIN[:12])
    checkout = root / ('nx2apple-win' if system == 'windows' else 'nxnative-mac')
    engine = checkout / 'engine' if system == 'windows' else checkout
    python = root / ('venv-win' if system == 'windows' else 'venv-mac') / ('Scripts/python.exe' if system == 'windows' else 'bin/python')
    return checkout, engine, python

def engine_log(root, system, mode, filename):
    checkout, _, _ = paths(root, system, mode)
    return checkout.parent / filename

def env_for(engine, python, system):
    env = os.environ.copy()
    # A PyInstaller one-file launcher changes loader paths. Do not pass its
    # bundled libraries to a separate system Python/compiler.
    if getattr(sys, 'frozen', False):
        original = env.pop('LD_LIBRARY_PATH_ORIG', None)
        if original is None: env.pop('LD_LIBRARY_PATH', None)
        else: env['LD_LIBRARY_PATH'] = original
    for key in ('PYTHONHOME','PYTHONPATH','NSPB_ALLOW_NON_WINDOWS','NSPB_MAC_METAL'):
        env.pop(key, None)
    env['PATH'] = os.pathsep.join([str(python.parent), '/opt/homebrew/bin' if system=='mac' else str(python.parent), env.get('PATH','')])
    env['NSPB_REPO'] = str(engine)
    if system == 'windows':
        env['NSPB_TOOLCHAIN_JSON'] = str(engine.parent.parent / 'windows-toolchain.json')
    env['PYTHONUNBUFFERED'] = '1'
    return env

def run_logged(args, cwd, env, log):
    # No shell, no keys in displayed command, and no automatic upload.
    with Path(log).open('a', encoding='utf-8') as f:
        result = subprocess.run([str(x) for x in args], cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    if result.returncode: raise RuntimeError(f'Local tool exited with code {result.returncode}. See {log}')

def git_head(checkout):
    return subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD'],text=True).strip()

def find_python(system):
    candidates = ([['py','-3.12'],['python']] if system=='windows' else [['/opt/homebrew/bin/python3.12'],['python3.12'],['python3']])
    if not getattr(sys,'frozen',False): candidates.insert(0,[sys.executable])
    for cmd in candidates:
        try:
            result = subprocess.check_output(cmd+['-c','import sys; print(int(sys.version_info >= (3,12)))'],text=True,timeout=15).strip()
            if result=='1': return cmd
        except (OSError,subprocess.SubprocessError): pass
    raise ValueError('Install Python 3.12 or newer from python.org, then restart NXFusion.')

# The Windows driver is maintained upstream. Do not report compiler readiness
# until its real ARM64 compile, link and Metal AIR/metallib probes all pass.
REQUIRED_PROBES = ('probe_compile', 'probe_link', 'probe_metal')

def configure_windows_tool(root, key, path):
    if key not in ('metal_dir', 'ios_sdk'):
        raise ValueError('Unknown tool selection.')
    root = Path(root).resolve(); path = Path(path).expanduser().resolve(strict=True)
    if not path.is_dir(): raise ValueError('Choose an installed tool folder.')
    if key == 'ios_sdk' and not (path.name.lower().endswith('.sdk') and any((path/n).is_file() for n in ('SDKSettings.plist','SDKSettings.json'))):
        raise ValueError('Choose the iPhoneOS SDK folder itself, containing SDKSettings.plist or SDKSettings.json.')
    if key == 'metal_dir' and not any((path / sub / 'metal.exe').is_file() and (path / sub / 'metallib.exe').is_file() for sub in ('', 'bin', 'ios/bin')):
        raise ValueError('Choose the installed Metal Developer Tools root or bin folder containing metal.exe and metallib.exe.')
    root.mkdir(parents=True, exist_ok=True)
    config = root/'windows-toolchain.json'
    data = json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
    if not isinstance(data, dict): raise ValueError('Invalid Windows toolchain settings.')
    data[key] = str(path)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=root, delete=False) as f:
        tmp = Path(f.name); json.dump(data, f, indent=2)
    try: os.replace(tmp, config)
    finally: tmp.unlink(missing_ok=True)
    return path

def validate_windows_report(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get('id'), str) or not isinstance(r.get('required'), bool) or r.get('state') not in ('ok','missing','wrong') for r in rows):
        raise ValueError('Invalid Windows compiler report.')
    by_id = {r['id']: r for r in rows}
    if len(by_id) != len(rows): raise ValueError('Duplicate Windows compiler checks.')
    failures = [f"{r['name'] if isinstance(r.get('name'), str) else r['id']}: {r.get('detail','not ready')}" for r in rows if r['required'] and r['state'] != 'ok']
    failures += [f'{name}: real compiler probe did not pass' for name in REQUIRED_PROBES if by_id.get(name, {}).get('state') != 'ok']
    if failures: raise ValueError('Windows compiler not ready: ' + '; '.join(failures) + '. See the log; select the SDK/Metal folders or install missing tools.')
    return rows

def windows_preflight(checkout, python, env, log):
    args = [str(python), '-m', 'nspb_qt.win.doctor', '--json']
    result = subprocess.run(args, cwd=checkout/'frontend-qt', env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, timeout=1200, **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    with Path(log).open('a', encoding='utf-8') as f:
        f.write('\nWindows compiler preflight (real compile, link, Metal shader probes)\n' + result.stdout + '\n' + result.stderr + '\n')
    try: rows = json.loads(result.stdout)
    except ValueError as e: raise ValueError(f'Windows compiler doctor did not produce a valid report. See {log}') from e
    validate_windows_report(rows)
    if result.returncode: raise ValueError(f'Windows compiler doctor failed (exit {result.returncode}). See {log}')
    with Path(log).open('a', encoding='utf-8') as f: f.write('Compiler preflight passed, including Metal AIR → metallib. Game compatibility not tested.\n')
    return rows

# Upstream fetchers verify their own pinned tool archives. No Apple SDK or
# proprietary compiler download is automated here; use authorized local copies.
WINDOWS_INSTALL = """from nspb_qt.win import fetch, toolchain as tc
rows = {r.id:r for r in tc.check_all(deep=False)}
for name, install in [('llvm', fetch.install_llvm), ('dotnet', fetch.install_dotnet), ('zstd', fetch.install_zstd)]:
    if name not in rows or not rows[name].ok:
        install(log=lambda s: print(s, flush=True))
"""

def setup(root, mode='fusion'):
    system=host(); checkout,engine,python=paths(root,system,mode)
    root=checkout.parent; root.mkdir(parents=True,exist_ok=True); log=root/'setup.log'
    if not shutil.which('git'): raise ValueError('Install Git from git-scm.com and restart NXFusion.')
    bootstrap=find_python(system); env=env_for(engine,python,system)
    pin=engine_pin(system,mode)
    url=WINDOWS_REPO if system=='windows' else MAC_REPO
    if not checkout.exists():
        run_logged(['git','clone','--no-checkout','-c','core.autocrlf=false',url,checkout],root,env,log)
        run_logged(['git','-C',checkout,'checkout','--detach',pin],root,env,log)
    if git_head(checkout)!=pin: raise ValueError('Engine revision mismatch. Use a fresh local engine folder; existing checkout not overwritten.')
    if not python.is_file(): run_logged(bootstrap+['-m','venv',str(python.parent.parent)],root,env,log)
    run_logged([python,'-m','pip','install',*PACKAGES,*(['PySide6','Pillow','unicorn'] if system=='windows' else [])],root,env,log)
    if system=='windows':
        run_logged([python,checkout/'tools/engine.py','sync'],checkout,env,log)
        run_logged([python,'-c',WINDOWS_INSTALL],checkout/'frontend-qt',env,log)
        windows_preflight(checkout,python,env,log)
    else:
        if not shutil.which('brew',path=env['PATH']): raise ValueError('Install Homebrew and Xcode first (see LOCAL-SETUP.md).')
        if mode == 'fusion':
            changed = fusion_engine.prepare_mac_overlay(engine)
            with log.open('a', encoding='utf-8') as f: f.write(f'NXFusion runtime overlay: {changed} files applied; all verified.\n')
        else:
            with log.open('a', encoding='utf-8') as f: f.write(f'Newer Mac engine: {pin}. Uses upstream runtime without older NXFusion overlays.\n')
        run_logged(['brew','install','xcodegen','zstd','glslang'],root,env,log)
        run_logged(['xcodebuild','-downloadComponent','MetalToolchain'],root,env,log)
    return str(log)

def build_args(root,source,output,target,keys='',title='',version='auto',system=None,mode='fusion'):
    system=system or host(); validate_target(system,target,mode)
    checkout,engine,python=paths(root,system,mode)
    source=Path(source).expanduser().resolve(strict=True); output=Path(output).absolute()
    if not source.is_dir() and (not source.is_file() or source.suffix.lower() not in ('.nsp','.xci','.nsz','.xcz','.nup','.nx')): raise ValueError('Choose your own game file or extracted dump folder. Extract ZIP archives first.')
    if output.exists() or output.is_symlink() or output.suffix!=('.ipa' if target=='ios' else '.app'): raise ValueError('Choose a new output with the correct extension.')
    if title and not re.fullmatch(r'(0100|0400)[0-9A-F]{12}',title.upper()): raise ValueError('Invalid base title ID.')
    if not re.fullmatch(r'auto|v[0-9]+',version): raise ValueError('Invalid game version.')
    args=[str(python)]
    if system=='windows': args+=['-m','nspb_qt.win.driver']
    else: args+=[str(engine/'scripts/build_ipa_from_nsp.py')]
    args += [str(source),'--platform',target,'-o',str(output)]
    if keys:
        k=Path(keys).expanduser().resolve(strict=True)
        if not k.is_file(): raise ValueError('Select your own local key file.')
        args+=['-k',str(k)]
    if title: args+=['--title-id',title.upper()]
    if version!='auto': args+=['--package',version]
    return args

def build(root,source,output,target,keys='',title='',version='auto',mode='fusion'):
    system=host(); checkout,engine,python=paths(root,system,mode)
    args=build_args(root,source,output,target,keys,title,version,system,mode)
    if not python.is_file() or not (engine/'scripts/build_ipa_from_nsp.py').is_file(): raise ValueError('Run Set up local engine first.')
    if git_head(checkout)!=engine_pin(system,mode): raise ValueError('Local engine revision mismatch.')
    output=Path(output).absolute(); output.parent.mkdir(parents=True,exist_ok=True); log=output.parent/'local-build.log'
    env=env_for(engine,python,system); cwd=checkout/'frontend-qt' if system=='windows' else engine
    overlay_count = 0
    if system=='windows': windows_preflight(checkout,python,env,log)
    elif mode=='fusion': overlay_count = fusion_engine.verify_mac_overlay(engine)
    run_logged(args,cwd,env,log)
    if target=='ios': check_ipa(output)
    else: app_executable(output)
    fusion_engine.write_receipt(output, system, target, engine_pin(system,mode), overlay_count)
    return output

def check_tools(root,mode='fusion'):
    system=host(); checkout,engine,python=paths(root,system,mode); log=checkout.parent/'tools.log'
    if not python.is_file(): raise ValueError('Set up the local engine first.')
    if system=='windows': windows_preflight(checkout,python,env_for(engine,python,system),log)
    else:
        for cmd in (['xcodebuild','-version'],['xcrun','-sdk','macosx','--find','metal'],['xcrun','-sdk','iphoneos','--find','metal']): run_logged(cmd,engine,env_for(engine,python,system),log)
    return str(log)
