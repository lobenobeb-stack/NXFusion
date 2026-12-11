"""Private CI route for user-owned NUP only. Never writes URL or keys to logs."""
import os, platform, re, shutil, subprocess, sys
from pathlib import Path
from fusioncore import cloud_input, mac077, next_windows


def job_root():
    base=Path(os.environ['RUNNER_TEMP']).resolve();root=(base/('nxfusion-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'])).resolve()
    if root.parent!=base or not re.fullmatch(r'nxfusion-\d+-\d+',root.name):raise RuntimeError('Invalid private job directory')
    return root


def target_for(value,host):
    if value not in ('ios','mac-app'):raise RuntimeError('Invalid game build target')
    if value=='mac-app' and host!='darwin':raise RuntimeError('Mac game apps require an Apple Silicon Mac runner')
    return value

def main(action):
    root=job_root()
    if action=='cleanup':
        if root.exists():shutil.rmtree(root)
        return
    target=target_for(os.environ.get('GAME_TARGET','ios'),sys.platform)
    root.mkdir(parents=True,exist_ok=True)
    if action=='stage':
        n=cloud_input.stage(os.environ.get('GAME_NUP_URL',''),os.environ.get('GAME_NUP_SHA256',''),root/'game.nup')
        # Documented estimate for the actual engine; conservative, not exact.
        required=n+10*1024**3
        if shutil.disk_usage(root).free<required:raise RuntimeError('Not enough free storage for game build; choose a larger disk or trusted self-hosted runner.')
        print('Private input verified:',n,'bytes')
    elif action=='build':
        title=os.environ.get('TITLE_ID','');version=os.environ.get('GAME_VERSION','auto')
        if sys.platform=='win32':
            job=next_windows.build(root/'engine-state',root/'game.nup',title,version,root/'out')
        elif sys.platform=='darwin' and platform.machine()=='arm64':
            job=mac077.build(root/'engine-state',root/'game.nup',title,version,root/'out',target=target)
        else:raise RuntimeError('Unsupported private build runner')
        dest=root/'deliverable';dest.mkdir(exist_ok=False)
        if target=='ios':
            if not (job/'game.ipa').is_file():raise RuntimeError('No validated IPA output')
            shutil.move(job/'game.ipa',dest/'game.ipa')
        else:
            if not (job/'game.app').is_dir():raise RuntimeError('No validated Mac app output')
            subprocess.run(['/usr/bin/ditto','-c','-k','--keepParent',str(job/'game.app'),str(dest/'game.app.zip')],check=True)
            if not (dest/'game.app.zip').is_file():raise RuntimeError('Mac app archive missing')
    else:raise RuntimeError('Unknown private build action')

if __name__=='__main__':
    try:main(sys.argv[1])
    except (OSError,ValueError,RuntimeError) as e:sys.exit(str(e))
