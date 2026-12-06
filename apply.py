"""Apply a pinned NXFusion source overlay; reject unexpected source revisions."""
import argparse, hashlib, json, pathlib, shutil
ROOT=pathlib.Path(__file__).resolve().parent

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None

def apply(engine):
    manifest=json.loads((ROOT/'manifest.json').read_text())
    todo=[]
    for name, spec in manifest['files'].items():
        dst=engine/name; src=ROOT/'overlay'/name
        if sha(src)!=spec['new']: raise ValueError(f'Overlay corrupt: {name}')
        actual=sha(dst)
        if actual==spec['new']: continue
        if actual not in [spec['old'], *spec.get('previous', [])]: raise ValueError(f'Source mismatch: {name}; no changes made')
        backup=dst.with_name(dst.name+'.nxfusion-v016.bak')
        if backup.exists(): raise ValueError(f'Backup already exists: {backup}')
        todo.append((src,dst,backup,actual))
    changed=[]
    try:
        for src,dst,backup,actual in todo:
            if actual: shutil.copy2(dst,backup)
            changed.append((dst,backup,actual))
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dst)
    except BaseException:
        for dst,backup,actual in reversed(changed):
            if actual: backup.replace(dst)
            else: dst.unlink(missing_ok=True)
        raise
    return len(todo)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('engine',type=pathlib.Path);a=p.parse_args()
    try: print(f'Applied {apply(a.engine.resolve())} source files (already applied files unchanged).')
    except (OSError,ValueError) as e:p.exit(1,f'{e}\n')
