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


def prepare_window(base, run=subprocess.run):
    """Display actual preparation stages. Only the main thread touches Tk."""
    import gc
    import queue
    import threading
    import tkinter as tk
    from tkinter import ttk

    # Dispose previous Tk callback cycles on the UI thread.
    gc.collect()
    root = tk.Tk()
    import runpy
    version = runpy.run_path(str(ROOT / 'fusioncore/release.py'))['VERSION']
    root.title(f'NXFusion Studio {version}')
    root.resizable(False, False)
    root.configure(bg='#111522')
    root.withdraw()
    image = tk.PhotoImage(file=str(ROOT / 'assets/nxfusion.png')).subsample(16)
    root.iconphoto(True, image)
    title = tk.Label(root, text='  NXFusion', image=image, compound='left',
                     font=('Helvetica', -28, 'bold'), bg='#111522', fg='#f2f4ff')
    title.pack(pady=(30, 9))
    status = tk.StringVar(value='Checking Studio requirements…')
    tk.Label(root, textvariable=status, bg='#111522', fg='#c4cde1',
             font=('Helvetica', -15), width=44).pack(padx=24, pady=9)
    progress = ttk.Progressbar(root, mode='indeterminate', length=318)
    progress.pack(pady=(6, 32))
    progress.start(15)
    root.update_idletasks()
    x = max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)
    y = max(0, (root.winfo_screenheight() - root.winfo_reqheight()) // 2)
    root.geometry(f'+{x}+{y}')
    root.deiconify()
    # Let dependency installation finish if minimized, so a partial install
    # cannot be mistaken for a successful setup on the next launch.
    root.protocol('WM_DELETE_WINDOW', root.iconify)
    messages = queue.Queue()
    outcome = []

    def stage(cmd, **kwargs):
        if cmd[1:3] == ['-m', 'venv']:
            messages.put('Preparing the private Studio environment…')
        elif cmd[1:3] == ['-m', 'pip']:
            messages.put('Installing Studio dependencies…')
        else:
            messages.put('Checking installed dependencies…')
        if os.name == 'nt':
            kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
        return run(cmd, **kwargs)

    def setup():
        try:
            result = prepare(base, stage)
        except Exception as error:
            result = error
        messages.put(result)

    def check():
        while not messages.empty():
            value = messages.get_nowait()
            if isinstance(value, str):
                status.set(value)
            else:
                outcome.append(value)
                progress.stop()
                root.quit()
                return
        root.after(40, check)

    worker = threading.Thread(target=setup, name='Studio-setup')
    worker.start()
    root.after(20, check)
    try:
        root.mainloop()
    finally:
        root.destroy()
        worker.join()
        # Break the recursive polling closure before another worker can run GC.
        check = None
    if not outcome:
        raise RuntimeError('Studio setup was interrupted.')
    result = outcome.pop()
    if isinstance(result, Exception):
        raise result.with_traceback(None)
    return result


def main():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError('NXFusion requires CPython 3.12 for this build route.')
    import tkinter  # ensure Python was installed with Tcl/Tk
    base = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local/share'))) / 'NXFusionVisualStudio'
    window = '--window' in sys.argv[1:]
    if window and os.name == 'nt':
        # pythonw has no standard streams. Keep failure evidence in a local log.
        base.mkdir(parents=True, exist_ok=True)
        with (base/'studio-launch.log').open('w', encoding='utf-8') as log:
            def logged(cmd, **kwargs):
                return subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, **kwargs)
            python, env = prepare_window(base, logged)
            return logged([str(python), str(ROOT/'studio.py')], cwd=ROOT, env=env,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode
    python, env = prepare_window(base) if window else prepare(base)
    return subprocess.call([str(python), str(ROOT/'studio.py')], cwd=ROOT, env=env)


if __name__ == '__main__':
    try:
        code = main()
    except (OSError, ImportError, RuntimeError, subprocess.SubprocessError) as exc:
        if sys.stderr:
            print('NXFusion setup failed:', exc, file=sys.stderr)
        code = 1
    if code and os.name == 'nt' and '--window' in sys.argv[1:]:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, 'Studio could not start. Check studio-launch.log in '
            '%LOCALAPPDATA%\\NXFusionVisualStudio or run Start-NXFusion.cmd for setup and repair.',
            'NXFusion Studio', 0x10)
    raise SystemExit(code)
