"""Start the existing Studio in a per-user virtual environment. No game inputs are read."""
import hashlib
import os
from pathlib import Path
import tempfile
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def interpreter(base):
    return base / 'studio-python' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def environment():
    env = os.environ.copy()
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    env['PYTHONUTF8'] = '1'
    env['PYTHONUNBUFFERED'] = '1'
    return env


def prepare(base, run=subprocess.run):
    python = interpreter(base)
    env = environment()
    base.mkdir(parents=True, exist_ok=True)
    created = not python.is_file()
    stamp = base / 'studio-requirements.sha256'
    req = ROOT / 'requirements.txt'
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    check = [str(python), '-I', '-c',
             'import tkinter, PIL.Image, lz4.block, capstone, zstandard; '
             'from cryptography.hazmat.primitives.asymmetric import ec; '
             'from cryptography import x509; '
             'import sys; sys.exit(0 if sys.version_info[:2] == (3,12) and capstone.cs_version()[0] == 5 else 1)']
    try:
        matches = stamp.read_text(encoding='ascii').strip() == digest
    except (OSError, UnicodeError):
        matches = False
    repair = False
    if not created and matches:
        try:
            if run(check, env=env, timeout=45).returncode == 0:
                return python, env
        except (OSError, subprocess.TimeoutExpired):
            pass
        repair = True
    stamp.unlink(missing_ok=True)
    if created or repair:
        run([sys.executable, '-m', 'venv', str(python.parent.parent)], check=True, env=env)
    install = [str(python), '-m', 'pip', 'install', '--only-binary=:all:']
    if repair:
        install.append('--force-reinstall')
    run([*install, '-r', str(req)], check=True, env=env)
    run(check, check=True, env=env, timeout=45)
    fd, tmp = tempfile.mkstemp(dir=base, prefix='.studio-requirements-')
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            stream.write(digest+'\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, stamp)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return python, env


def main():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError('NXFusion requires CPython 3.12 for this build route.')
    import tkinter  # ensure Python was installed with Tcl/Tk
    base = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local/share'))) / 'NXFusionVisualStudio'
    python, env = prepare(base)
    return subprocess.call([str(python), str(ROOT/'studio.py')], cwd=ROOT, env=env)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print('NXFusion setup failed:', exc, file=sys.stderr)
        raise SystemExit(1)
