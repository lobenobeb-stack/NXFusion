"""Apply a narrowly scoped update to the Orion v0.37.3 source checkout."""
import argparse
import ast
from pathlib import Path
import shutil
import sys

OLD_GUI = '''def prepare_gui():
    python=gui_python()
    if not python.is_file(): call([sys.executable,'-m','venv',VENV])
    probe=[str(python),'-c','from PySide6 import QtCore, QtGui, QtWidgets, QtSvg']
    if subprocess.run(probe,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        call([python,'-m','pip','install','--disable-pip-version-check','PySide6-Essentials'])
    call(probe)'''
NEW_GUI = '''def stable_python(version):
    return tuple(version[:2]) == (3, 12) and version[3] == 'final'


def compatible_gui_python(python):
    if not python.is_file():
        return False
    code = ("import sys, platform; "
            "assert sys.version_info[:2] == (3, 12) and sys.version_info.releaselevel == 'final'; "
            "assert sys.platform != 'darwin' or platform.machine() == 'arm64'")
    try:
        return subprocess.run([str(python), '-c', code], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def prepare_gui():
    python = gui_python()
    if not compatible_gui_python(python):
        if VENV.exists():
            backup = VENV.with_name('.gui-venv-backup-' + str(time.time_ns()))
            VENV.rename(backup)
            print('Previous GUI environment preserved at ' + str(backup), flush=True)
        call([sys.executable, '-m', 'venv', VENV])
    if not compatible_gui_python(python):
        raise RuntimeError('Could not create a stable Python 3.12 GUI environment.')
    probe = [str(python), '-X', 'faulthandler', '-c',
             'from PySide6 import QtCore, QtGui, QtWidgets, QtSvg']
    if subprocess.run(probe, timeout=60).returncode:
        call([python, '-m', 'pip', 'install', '--disable-pip-version-check',
              '--force-reinstall', '--no-cache-dir', 'PySide6-Essentials'])
    call(probe, timeout=60)'''
OLD_VERSION = "    if sys.version_info[:2] != (3,12): raise RuntimeError('Use Python 3.12 (py -3.12 on Windows, python3.12 on macOS).')"
NEW_VERSION = "    if not stable_python(sys.version_info): raise RuntimeError('Use stable Python 3.12 from python.org; alpha, beta and release candidate builds are unsupported.')"
OLD_LAUNCH = "        if not gui_python().is_file() or not (ROOT/'NXFUSION-ATTRIBUTION.md').is_file(): raise RuntimeError('Run Install NXFusion first.')"
NEW_LAUNCH = "        if not (ROOT/'NXFUSION-ATTRIBUTION.md').is_file(): raise RuntimeError('Run Install NXFusion first.')\n        prepare_gui()"


def transform(source):
    pairs = [(OLD_GUI, NEW_GUI), (OLD_VERSION, NEW_VERSION), (OLD_LAUNCH, NEW_LAUNCH),
             ('except (OSError, subprocess.CalledProcessError, ValueError, RuntimeError) as e:',
              'except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError, RuntimeError) as e:')]
    if all(new in source for _, new in pairs):
        return source
    for old, new in pairs:
        if source.count(old) != 1:
            raise ValueError('Source does not match expected Orion installer; no changes written.')
        source = source.replace(old, new, 1)
    ast.parse(source)
    return source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo', type=Path)
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    path = a.repo / 'orion' / 'install_nxfusion.py'
    source = path.read_text(encoding='utf-8')
    updated = transform(source)
    if source == updated:
        print('Already patched.')
    elif a.check:
        print('Compatible source; no files changed.')
    else:
        backup = path.with_suffix('.py.pre-stability-update')
        if backup.exists():
            raise ValueError('Backup already exists; refusing to overwrite it.')
        shutil.copy2(path, backup)
        path.write_text(updated, encoding='utf-8', newline='\n')
        print('Updated', path, '\nBackup:', backup)

if __name__ == '__main__':
    try: main()
    except (OSError, ValueError, SyntaxError) as e:
        sys.exit(str(e))
