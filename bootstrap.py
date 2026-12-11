"""Start the existing Studio in a per-user virtual environment. No game inputs are read."""
import hashlib
import os
from pathlib import Path
import shutil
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
    if not python.is_file():
        run([sys.executable, '-m', 'venv', str(python.parent.parent)], check=True, env=env)
    stamp = base / 'studio-requirements.sha256'
    req = ROOT / 'requirements.txt'
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    check = [str(python), '-c', 'import tkinter, PIL, lz4, capstone, zstandard']
    if not stamp.is_file() or stamp.read_text().strip() != digest or run(check, env=env).returncode:
        run([str(python), '-m', 'pip', 'install', '--only-binary=:all:', '-r', str(req)], check=True, env=env)
        run(check, check=True, env=env)
        tmp = stamp.with_suffix('.tmp'); tmp.write_text(digest+'\n'); tmp.replace(stamp)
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
