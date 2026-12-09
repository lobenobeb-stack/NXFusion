"""Install the independent room prototype and diagnostic button into Orion v0.37.7 source."""
import argparse, os, shutil, tempfile
from pathlib import Path
from room_integration import transform


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('repo',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    base=a.repo/'orion'; target=base/'install_nxfusion.py'
    if base.is_symlink() or target.is_symlink(): raise ValueError('Refusing symbolic link')
    old=target.read_text(encoding='utf-8');new=transform(old)
    here=Path(__file__).resolve().parent
    copies=[]
    for name in ('fusion_room.py','test_fusion_room.py'):
        dest=base/name; data=(here/name).read_bytes()
        if dest.is_symlink() or (dest.exists() and dest.read_bytes()!=data): raise ValueError('Conflicting local file: '+str(dest))
        if not dest.exists(): copies.append((dest,data))
    backup=target.with_suffix('.py.pre-room-preview')
    if old!=new and backup.exists(): raise ValueError('Backup exists: '+str(backup))
    if a.check:
        print('Validated room update anchors; no files changed.');return
    if old!=new: shutil.copy2(target,backup)
    for dest,data in copies:
        with dest.open('xb') as f:f.write(data)
    if old!=new:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',newline='\n',dir=base,delete=False) as f:
            f.write(new);tmp=Path(f.name)
        try:os.replace(tmp,target)
        finally:tmp.unlink(missing_ok=True)
    print('Room prototype installed. Rerun Orion installer. Local diagnostic only; game networking unchanged.')

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,SyntaxError) as e:raise SystemExit(str(e))
