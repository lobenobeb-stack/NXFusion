"""NXFusion's local Windows tool preferences, independent of engine revision.

Only reuse previously selected and still valid local folders. Never scan
unrelated applications, download proprietary SDKs, store keys or select
an ambiguous old tool configuration. Slot-specific settings take priority.
"""
import json
from pathlib import Path
from .build import BuildError
from .mac_reliability import _atomic_json

KEYS=('ios_sdk','metal_dir')
MAX_CONFIG=64*1024
MAX_SLOTS=128

def read_config(path):
    path=Path(path)
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_CONFIG:
        raise BuildError('Invalid local tool configuration: '+path.name)
    try:
        record=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError,RecursionError) as e:
        raise BuildError('Unreadable local tool configuration: '+path.name) from e
    if not isinstance(record,dict):
        raise BuildError('Invalid local tool configuration: '+path.name)
    return record

def valid_paths(record,verify):
    result={}
    for k in KEYS:
        v=record.get(k)
        if not isinstance(v,str) or not v:
            continue
        try:
            result[k]=str(verify(k,v))
        except (OSError,ValueError,TypeError,BuildError):
            pass
    return result

def shared_file(base):
    return Path(base).resolve()/'windows-tool-preferences.json'

def remember(base,values,verify):
    """Caller holds current engine lock. Preserve unrelated tool settings."""
    path=shared_file(base)
    current=read_config(path)
    selected=valid_paths(values,verify)
    if set(values)!=set(selected):
        raise BuildError('Selected tool path is no longer valid.')
    if selected:
        path.parent.mkdir(parents=True,exist_ok=True)
        _atomic_json(path,dict(current,**selected))
    return selected

def reuse(base,slot,verify,log=print):
    base=Path(base).resolve();slot=Path(slot)
    dest=slot/'toolchain.json'
    current=read_config(dest)
    try:
        shared=valid_paths(read_config(shared_file(base)),verify)
    except (OSError,BuildError):
        shared={}
        log('[Setup] Shared tool preferences unreadable; keeping existing engine settings.')
    missing=[k for k in KEYS if k not in current]
    additions={k:shared[k] for k in missing if k in shared}
    remaining=[k for k in missing if k not in additions]
    # Legacy slots are application-owned configurations only. Do not follow
    # links or select arbitrarily if more than one distinct valid path exists.
    root=base/'upstream-runtimes'
    if remaining and root.is_dir() and not root.is_symlink():
        candidates={k:set() for k in remaining}
        slots=[]
        for p in root.iterdir():
            if p.name.startswith('fusion') and p.is_dir() and not p.is_symlink() and not getattr(p,'is_junction',lambda:False)():
                slots.append(p)
                if len(slots)>MAX_SLOTS:break
        if len(slots)<=MAX_SLOTS:
            for p in slots:
                if p==slot:continue
                try:old=valid_paths(read_config(p/'toolchain.json'),verify)
                except (OSError,BuildError):continue
                for k in remaining:
                    if k in old:candidates[k].add(old[k])
            for k,paths in candidates.items():
                if len(paths)==1:additions[k]=next(iter(paths))
                elif len(paths)>1:log('[Setup] Several prior '+k+' locations exist; select the intended folder once.')
    if additions:
        dest.parent.mkdir(parents=True,exist_ok=True)
        _atomic_json(dest,dict(current,**additions))
        for k in additions:log('[Setup] Reusing previously configured '+k+' across engine versions.')
    # Preserve explicit settings even if unavailable: preflight will report
    # them, instead of silently switching to some other SDK or toolchain.
    return dict(current,**additions)
