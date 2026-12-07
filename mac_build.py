"""Local Apple Silicon build/launch route. No upload, signing bypass or bundled games."""
import os
import platform
import plistlib
import re
import subprocess
from pathlib import Path

PIN = 'efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac'
FORMATS = {'.nsp', '.xci', '.nsz', '.xcz', '.nup', '.nx', '.zip'}


def require_mac():
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('Local game building and playback require an Apple Silicon Mac running natively.')


def app_executable(app):
    app = Path(app).resolve(strict=True)
    if not app.is_dir() or app.suffix.lower() != '.app':
        raise ValueError('Choose a macOS .app bundle.')
    metadata = app / 'Contents/Info.plist'
    if metadata.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('Invalid app metadata size.')
    info = plistlib.loads(metadata.read_bytes())
    name = info.get('CFBundleExecutable')
    if not isinstance(name, str) or not name or Path(name).name != name or name in ('.', '..'):
        raise ValueError('Invalid app executable name.')
    exe = app / 'Contents/MacOS' / name
    if not exe.is_file() or not exe.resolve().is_relative_to(app) or not os.access(exe, os.X_OK):
        raise ValueError('App executable is missing, unsafe or not executable.')
    return exe


def build_command(engine, python, source, output, keys=None, title='', version='auto'):
    engine = Path(engine).expanduser().resolve(strict=True)
    # Do not resolve the Python venv symlink: its invocation path identifies the venv.
    python = Path(python).expanduser().absolute()
    source = Path(source).expanduser().resolve(strict=True)
    output = Path(output).absolute()
    script = engine / 'scripts/build_ipa_from_nsp.py'
    if not script.is_file() or not python.is_file() or not os.access(python, os.X_OK):
        raise ValueError('Select a prepared nxnative checkout and its executable Python.')
    if not source.is_dir() and (not source.is_file() or source.suffix.lower() not in FORMATS):
        raise ValueError('Select an owned game file or dump folder.')
    if output.suffix != '.app' or output.exists() or output.is_symlink():
        raise ValueError('Output must be a new .app bundle.')
    title = title.strip().upper()
    if title and not re.fullmatch(r'(0100|0400)[0-9A-F]{12}', title):
        raise ValueError('Invalid base title ID.')
    if not re.fullmatch(r'auto|v[0-9]+', version):
        raise ValueError('Version must be auto or v<number>.')
    args = [str(python), str(script), str(source), '--platform', 'mac-app', '-o', str(output)]
    if title: args += ['--title-id', title]
    if version != 'auto': args += ['--package', version]
    if keys:
        keyfile = Path(keys).expanduser().resolve(strict=True)
        if not keyfile.is_file(): raise ValueError('Choose your own key file.')
        args += ['-k', str(keyfile)]
    return args


def build_mac(engine, python, source, output, keys=None, title='', version='auto'):
    require_mac()
    engine = Path(engine).expanduser().resolve(strict=True)
    args = build_command(engine, python, source, output, keys, title, version)
    revision = subprocess.check_output(['/usr/bin/git', '-C', str(engine), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != PIN:
        raise ValueError('Engine revision mismatch. Prepare the pinned checkout using MAC-SETUP.md.')
    output = Path(output).absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = output.parent / 'mac-build.log'
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(Path(args[0]).parent), '/opt/homebrew/bin', '/opt/homebrew/sbin', '/usr/bin', '/bin', '/usr/sbin', '/sbin', env.get('PATH', '')])
    with log_path.open('xb') as log:
        result = subprocess.run(args, cwd=engine, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise RuntimeError(f'Mac build failed ({result.returncode}). Private log: {log_path}')
    app_executable(output)
    return output


def launch_mac(app):
    require_mac()
    app_executable(app)
    result = subprocess.run(['/usr/bin/open', str(Path(app).resolve())], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'macOS could not open the app.')
