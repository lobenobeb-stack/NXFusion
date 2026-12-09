"""Apply integrated Orion stability, compatibility, IPA naming and network options."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile
import apply_update as base
import ipa_naming
import network


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    # Previous integrated transform cannot recognize its original output after network
    # extension? It still contains the original NEW_BRAND/NEW_ACCEPT as substring
    # except the accepted list. Skip prior transform on already network-patched source.
    def installer(s):
        if 'brand_compat_base = brand' in s: return network.installer(s)
        return network.installer(base.transform(s))
    def tests(s):
        if 'env_a = (ios_env_file_text' in s: return network.fixture(s)
        return network.fixture(base.transform_tests(s))
    paths=[('orion/install_nxfusion.py',installer),('orion/test_installer.py',tests),
           ('ci/orion_build.py',lambda s: network.ci(ipa_naming.build(s))),
           ('ci/test_orion_build.py',ipa_naming.tests),
           ('.github/workflows/build.yml',lambda s: network.workflow(ipa_naming.workflow(s)))]
    pending=[]
    for rel,fn in paths:
        path=a.repo/rel
        if path.is_symlink(): raise ValueError('Refusing symlink: '+str(path))
        old=path.read_text(encoding='utf-8'); new=fn(old)
        if new!=old:
            backup=path.with_suffix(path.suffix+'.pre-network-preview')
            if backup.exists(): raise ValueError('Backup exists: '+str(backup))
            pending.append((path,backup,new))
    if a.check:
        print('Validated anchors; no writes. Pending:',len(pending));return
    for path,backup,_ in pending: shutil.copy2(path,backup)
    for path,_,new in pending:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',newline='\n',dir=path.parent,delete=False) as f:
            f.write(new);tmp=Path(f.name)
        try: os.replace(tmp,path)
        finally: tmp.unlink(missing_ok=True)
        print('Updated:',path)
    print('Rerun the Orion installer to regenerate the GUI. No game or networking test performed.')

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,SyntaxError) as exc: raise SystemExit(str(exc))
