"""Windows setup executable: install the actual Orion source launcher, not a frozen engine."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

FILES = ('install_nxfusion.py', 'orion_layout.py', 'nxfusion.png', 'nxfusion.ico',
         'UPSTREAM-LICENSE.txt', 'README.txt', 'Install NXFusion.cmd', 'Launch NXFusion.cmd')


def install_payload(source, destination):
    source, destination = Path(source), Path(destination)
    missing = [name for name in FILES if not (source / name).is_file()]
    if missing:
        raise RuntimeError('Incomplete installer payload: ' + ', '.join(missing))
    destination.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(source / name, destination / name)
    return destination / 'install_nxfusion.py'


def main():
    if sys.platform != 'win32':
        raise RuntimeError('This setup executable is for Windows.')
    if shutil.which('git') is None:
        raise RuntimeError('Install Git for Windows, then reopen this setup.')
    py = shutil.which('py')
    if not py or subprocess.run([py, '-3.12', '-c', 'import sys; assert sys.version_info[:2] == (3,12)']).returncode:
        raise RuntimeError('Install Python 3.12 with the Windows Python launcher (py), then reopen this setup.')
    resource = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / 'payload'
    dest = Path(os.environ['LOCALAPPDATA']) / 'NXFusion' / 'Orion-0.37.3'
    entry = install_payload(resource, dest)
    print('Installing NXFusion Orion in', dest, flush=True)
    subprocess.run([py, '-3.12', str(entry)], cwd=dest, check=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        print('NXFusion setup stopped:', exc, file=sys.stderr)
        try:
            input('Press Enter to close...')
        except (EOFError, OSError):
            pass
        sys.exit(1)
