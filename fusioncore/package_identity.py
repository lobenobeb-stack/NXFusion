"""Metadata-only adapter around the reviewed engine's public package-reader helpers.
No filename identity guesses, key storage, automatic provisional profiles or build.
"""
import json, re, subprocess, tempfile
from pathlib import Path
from .build import BuildError

SUFFIXES={'.nsp','.xci','.nsz','.xcz'}

def input_files(folder, suffixes):
    """Match the engine's case-insensitive listing, excluding macOS metadata."""
    for path in folder.iterdir():
        if path.name.startswith('._') or path.suffix.lower() not in suffixes:
            continue
        if path.is_symlink():
            raise BuildError('Linked game packages are not supported. Select the original files.')
        if path.is_file():
            yield path


def package_folder(source):
    source=Path(source).resolve(strict=True)
    folder=source.parent if source.is_file() else source
    files=list(input_files(folder, SUFFIXES))
    if not files or len(files)>128:
        raise BuildError('Choose a folder containing 1–128 local game packages.')
    if source.is_file() and (len(files)!=1 or files[0]!=source):
        raise BuildError('Select the dedicated game folder to include its base, updates and DLC explicitly.')
    if (folder/'base').exists() or any(input_files(folder, {'.nup'})):
        raise BuildError('Do not mix NUP/dump and NSP/XCI inputs.')
    return folder

def validate_identity(record, title='', version='auto'):
    title=title.strip().upper();version=version.strip().lower()
    if not isinstance(record,dict) or set(record)!={'title','versions'}:
        raise BuildError('Invalid package metadata report.')
    actual=record['title'];versions=record['versions']
    if not isinstance(actual,str) or not re.fullmatch(r'0100[0-9A-F]{9}000',actual):
        raise BuildError('Package reader did not identify a Switch 1 base title.')
    if title and title!=actual:raise BuildError('Requested title differs from package metadata.')
    if not isinstance(versions,list) or not 1<=len(versions)<=128 or any(
        not isinstance(v,str) or not re.fullmatch(r'v(?:0|[1-9][0-9]{0,9})',v) or int(v[1:])>0xffffffff for v in versions):
        raise BuildError('Invalid package update metadata.')
    if len(set(versions))!=len(versions):raise BuildError('Duplicate package versions.')
    versions=sorted(versions,key=lambda v:int(v[1:]),reverse=True)
    if version not in ('','auto'):
        if version not in versions:raise BuildError('Requested update is not present in the package metadata.')
        versions=[version]
    return {'title':actual,'version':versions[0],'versions':versions}

# Runs only in the pinned engine's Python process. Calls reviewed reader APIs
# rather than implementing a package parser or running the full builder.
PROBE = r'''
import importlib, json, os, sys
from pathlib import Path
root, folder, keys, mode, title, dest = sys.argv[1:]
root, folder, keys, dest = map(Path,(root,folder,keys,dest))
try:
    if mode=='windows':
        from nspb_qt.win import driver, shim
        env=shim.build_env(python_exe=sys.executable)
        os.environ.clear();os.environ.update(env)
        sys.path.insert(0,str(shim.shim_dir()))
        if 'sitecustomize' not in sys.modules:
            try:import sitecustomize
            except ImportError:pass
        module=driver.load_upstream(root)
        driver.patch(module,root)
    elif mode=='mac':
        sys.path.insert(0,str(root/'scripts'))
        module=importlib.import_module('build_ipa_from_nsp')
        env=dict(os.environ)
    else:raise RuntimeError('Unknown metadata reader mode')
    # The upstream family map collapses duplicate base/update records.
    # Check the original content metadata before accepting its selection.
    seen = {}
    with module.package_reader(root,keys,env) as reader:
        def checked_contents(paths):
            metas = reader.contents(paths)
            for path in paths:
                rows = metas.get(path, [])
                if isinstance(rows, str):
                    continue
                for kind, tid, v in rows:
                    if kind not in ('Application','Patch','AddOnContent'):
                        continue
                    key = (kind,tid,None if kind=='Application' else v)
                    seen.setdefault(key,set()).add(path)
            return metas
        app,family=module.scan_nsps(folder,checked_contents,int(title,16) if title else None)
    for (kind,tid,v),paths in seen.items():
        base = (tid & ~0xfff) - (0x1000 if kind=='AddOnContent' else 0)
        if base==app and len(paths)>1:
            sys.exit(3)
    if any(version==family.get('base_version',0) for version,path in family['updates']):
        sys.exit(3)
    result={'title':f'{app:016X}','versions':list(module.nsp_versions(family))}
    dest.write_text(json.dumps(result),encoding='utf-8')
except Exception:
    # Do not copy potentially sensitive upstream diagnostics or local paths.
    sys.exit(2)
'''

def identify(root,python,env,source,keys,title='',version='auto',*,checkout=None,log=print):
    folder=package_folder(source)
    if not keys or not Path(keys).is_file():raise BuildError('Choose your authorized local key file.')
    if title and not re.fullmatch(r'0100[0-9A-Fa-f]{9}000',title.strip()):
        raise BuildError('Optional package title ID must identify a Switch 1 base game.')
    with tempfile.TemporaryDirectory(prefix='fusion-package-') as tmp:
        result=Path(tmp)/'identity.json'
        mode='windows' if checkout else 'mac'
        log('[Input] Reading package metadata with the pinned local engine')
        try:
            proc=subprocess.run([str(python),'-u','-c',PROBE,str(root),str(folder),
                    str(Path(keys).resolve()),mode,title.strip(),str(result)],
                    cwd=Path(checkout)/'frontend-qt' if checkout else root,
                    env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,timeout=1200)
        except (OSError,subprocess.TimeoutExpired) as e:
            raise BuildError('Package metadata reader could not finish; check dependencies and input.') from None
        if proc.returncode == 3:
            raise BuildError('Conflicting package metadata. Keep one base and one copy of each update or DLC version.')
        if proc.returncode or not result.is_file() or result.stat().st_size>8192:
            raise BuildError('Cannot identify package: check local keys, complete base game, dependencies and ambiguity.')
        try:record=json.loads(result.read_text(encoding='utf-8'))
        except (OSError,ValueError):raise BuildError('Invalid package identity report.') from None
    return dict(validate_identity(record,title,version),source=folder,kind='package')
