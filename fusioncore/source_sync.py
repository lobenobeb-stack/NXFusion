"""Opt-in, isolated merge of two explicitly pinned, attributed source trees.
No automatic conflict resolution, no modifications to the established backend.
A clean Git merge is NOT a tested Windows port.
"""
from pathlib import Path
import shutil, tempfile, os, stat, sys
from . import engine, windows_build
from .build import BuildError
from .engine import git, EngineError


def verify(root, windows_pin=None, upstream_pin=None):
    w=windows_pin or windows_build.PIN; u=upstream_pin or engine.PIN
    root=Path(root).resolve()
    # Exactly the two pinned parents, in that order. A clean tree alone does not
    # establish runtime compatibility; compiler and game checks are separate.
    parents=git(root,'rev-list','--parents','-n','1','HEAD').split()
    if len(parents)!=3 or parents[1:]!=[w,u]:
        raise BuildError('Experimental checkout is not the expected two-pin merge. No files overwritten.')
    if git(root,'status','--porcelain'):
        raise BuildError('Experimental checkout contains local changes; keep them separately.')
    if not all((root/p).is_file() for p in windows_build.REQUIRED) or not (root/'dm/host').is_dir():
        raise BuildError('Merged source is missing required Windows build components.')
    return {'head':parents[0],'windows_pin':w,'upstream_pin':u,'path':str(root),'windows_verified':False}



def _retry_readonly(function, path, error, *, windows):
    # Called only by rmtree on an isolated temporary Git checkout. Never
    # change permissions of a symlink or suppress an unrelated error.
    if (not windows or not isinstance(error, PermissionError)
            or function not in (os.unlink, os.remove, os.rmdir)
            or os.path.islink(path)):
        raise error
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    function(path)


def _remove_checkout(temp):
    def onexc(function, path, error):
        _retry_readonly(function, path, error, windows=os.name == 'nt')
    if sys.version_info >= (3, 12):
        shutil.rmtree(temp, onexc=onexc)
    else:
        shutil.rmtree(temp, onerror=lambda f, p, exc: onexc(f, p, exc[1]))

def prepare(base, log=print, *, windows_repo=None, upstream_repo=None, windows_pin=None, upstream_pin=None):
    w=windows_pin or windows_build.PIN; u=upstream_pin or engine.PIN
    root=Path(base).resolve()/'upstream-runtimes'/('sync-'+w+'-'+u)
    if root.exists():
        verify(root,w,u);log('[Sync] Reusing clean isolated two-pin merge.');return root
    root.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.sync-',dir=root.parent))
    try:
        git(temp,'init',log=log)
        git(temp,'config','core.autocrlf','false')
        git(temp,'config','user.name','NXFusion source integration')
        git(temp,'config','user.email','nxfusion-local@invalid')
        git(temp,'config','commit.gpgsign','false')
        # Full commit histories are needed for a genuine merge base, not a shallow
        # checkout or an unrelated-histories merge. No moving branch tips.
        for label,repo,pin in [('Windows',windows_repo or windows_build.REPO,w),('Upstream',upstream_repo or engine.UPSTREAM,u)]:
            log(f'[Sync] Fetching {label} revision {pin} with history (may be large).')
            git(temp,'-c','http.version=HTTP/1.1','fetch','--no-tags',repo,pin,log=log)
            if git(temp,'rev-parse','FETCH_HEAD')!=pin:raise BuildError('Fetched unexpected commit')
        try:git(temp,'merge-base',w,u)
        except EngineError as exc:raise BuildError('No shared Git history between pinned sources; cannot safely sync.') from exc
        git(temp,'checkout','-b','nxfusion/experimental-sync',w,log=log)
        try:
            git(temp,'-c','core.hooksPath='+str(temp/'.git'/'disabled-hooks'), 'merge','--no-ff','--no-edit','-m','NXFusion experimental pinned source integration',u,log=log)
        except EngineError as exc:
            conflicts=git(temp,'diff','--name-only','--diff-filter=U').splitlines()
            if conflicts:log('[Sync conflicts] '+', '.join(conflicts[:30]))
            raise BuildError('Experimental source merge failed; existing backend untouched. Review conflicts in the console. No game compilation attempted.') from exc
        verify(temp,w,u)
        if root.exists():raise BuildError('Sync destination appeared during setup; refusing to overwrite.')
        temp.rename(root)
        log('[Sync] Clean source merge created. Windows compilation and gameplay remain unverified.')
        return root
    finally:
        if temp.exists():_remove_checkout(temp)
