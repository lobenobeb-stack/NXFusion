"""Prepare a clean pinned Orion source tree and apply all v0.37.8 patches."""
from pathlib import Path
import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile

PIN = '1b0748beaf3ab7ee6b45fcee8eff7e6ddbdeba0d'
URL = 'https://github.com/lobenobeb-stack/NXFusion.git'
HERE = Path(__file__).resolve().parent
VERSION = '0.37.8'


def run(*args, cwd=None):
    subprocess.run([str(x) for x in args], cwd=cwd, check=True)


def check_python():
    if sys.version_info[:2] != (3,12) or sys.version_info.releaselevel != 'final':
        raise RuntimeError('Use stable Python 3.12 (not a prerelease).')
    if sys.platform == 'darwin' and platform.machine() != 'arm64':
        raise RuntimeError('Apple Silicon native ARM64 Python is required.')


def prepare(repo):
    """Apply patches to a clean checkout; do not edit existing installed games."""
    for script in ('apply_network.py','apply_room.py'):
        run(sys.executable, HERE/script, repo, '--check')
        run(sys.executable, HERE/script, repo)
    from platform_packaging import update_ui_version
    layout = repo/'orion'/'orion_layout.py'
    layout.write_text(update_ui_version(layout.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
    run(sys.executable, '-m', 'unittest', 'discover', '-s', str(HERE), '-q')


def checkout(repo):
    if repo.exists():
        raise RuntimeError(f'Destination already exists: {repo}. Use the Launch shortcut in its orion folder, or select a new destination.')
    repo.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nxfusion-stage-',dir=repo.parent) as tmp:
        stage = Path(tmp)/'source'
        run('git','init',stage)
        run('git','-C',stage,'remote','add','origin',URL)
        run('git','-C',stage,'fetch','--depth','1','origin',PIN)
        run('git','-C',stage,'checkout','--detach','FETCH_HEAD')
        actual = subprocess.check_output(['git','-C',str(stage),'rev-parse','HEAD'],text=True).strip()
        if actual != PIN: raise RuntimeError('Unexpected source revision.')
        prepare(stage)
        if repo.exists(): raise RuntimeError('Destination appeared during installation; not replacing it.')
        stage.rename(repo)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--destination',type=Path)
    p.add_argument('--prepare-existing',type=Path,help='Apply to a fresh checkout at the pinned revision (for packaging CI).')
    p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();check_python()
    if a.prepare_existing:
        repo=a.prepare_existing.resolve()
        actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
        if actual!=PIN: raise RuntimeError('Expected pinned NXFusion source revision.')
        if subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],text=True).strip():
            raise RuntimeError('Packaging requires a fresh, clean source checkout.')
        prepare(repo);return
    if sys.platform=='win32': default=Path(os.environ['LOCALAPPDATA'])/'NXFusion'/('Orion-'+VERSION+'-Source')
    elif sys.platform=='darwin': default=Path.home()/'Library'/'Application Support'/'NXFusion'/('Orion-'+VERSION+'-Source')
    else: raise RuntimeError('Use Windows or Apple Silicon macOS.')
    repo=(a.destination or default).expanduser().resolve()
    if shutil.which('git') is None: raise RuntimeError('Install Git, then reopen the installer.')
    if repo.exists():
        # Do not overwrite existing installations; only launch our prepared source.
        marker=repo/'orion'/'install_nxfusion.py'
        if not marker.is_file() or 'brand_network_base = brand' not in marker.read_text(encoding='utf-8'):
            raise RuntimeError('Existing folder is not the prepared room update. Choose a different destination.')
        print('Using previously prepared source:',repo)
    else: checkout(repo)
    print('Prepared source:',repo,flush=True)
    if not a.prepare_only: run(sys.executable,repo/'orion'/'install_nxfusion.py',cwd=repo/'orion')

if __name__=='__main__':
    try:main()
    except (OSError,RuntimeError,subprocess.CalledProcessError,KeyError) as e:raise SystemExit(f'NXFusion setup stopped: {e}')
