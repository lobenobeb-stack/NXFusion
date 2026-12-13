"""Bounded, allowlisted private build evidence. Never publish logs, input or secrets."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

STAGES = frozenset(('setup','input','toolchain','storage','cache','compile','validation','publish'))
KINDS = STAGES | {'memory','input_or_profile','artifact_validation','compiler_or_runtime'}
OUTCOMES = frozenset(('success','failure','cancelled','skipped'))
MAX_REPORT = 1024 * 1024


def job_root(env):
    run, attempt = env['GITHUB_RUN_ID'], env['GITHUB_RUN_ATTEMPT']
    if not re.fullmatch(r'\d+',run) or not re.fullmatch(r'\d+',attempt):
        raise ValueError('Invalid run identity')
    base = Path(env['RUNNER_TEMP']).resolve()
    root = base / f'nxfusion-{run}-{attempt}'
    if root.is_symlink():
        raise ValueError('Symlinked job directory refused')
    return root


def enum_value(value, allowed):
    return value if isinstance(value,str) and value in allowed else 'unknown'


def read_report(root):
    out = root/'out'
    if not out.is_dir() or out.is_symlink():
        return {}
    candidates = []
    for p in out.iterdir():
        if not (p.name.startswith('fusion077-mac-') or p.match('NXFusion-*-Mac-*')) or p.is_symlink() or not p.is_dir():
            continue
        r = p/'build-report.json'
        try:
            st = r.lstat()
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode) and st.st_size <= MAX_REPORT:
            candidates.append(r)
        if len(candidates)>1:
            return {} # no guessing between reports
    if len(candidates)!=1:
        return {}
    try:
        with candidates[0].open('rb') as f:
            raw=f.read(MAX_REPORT+1)
        if len(raw)>MAX_REPORT:
            return {}
        data=json.loads(raw)
        return data if isinstance(data,dict) else {}
    except (OSError, ValueError, UnicodeError):
        return {}


def failure_evidence(root, env):
    r=read_report(root)
    p=r.get('p3r_compatibility')
    tool=r.get('toolchain')
    return {
        'schema':1,
        'target':enum_value(env.get('GAME_TARGET'), {'ios','mac-app'}),
        'steps':{name:enum_value(env.get('OUTCOME_'+name.upper()), OUTCOMES)
                 for name in ('dependencies','setup','stage','build')},
        'failure_stage':enum_value(r.get('failure_stage'), STAGES),
        'failure_kind':enum_value(r.get('failure_kind'), KINDS),
        'apple_toolchain_passed':isinstance(tool,dict) and tool.get('compile_link_metal_passed') is True,
        'persona_region_rewrite_verified':isinstance(p,dict) and p.get('rewrite_verified') is True,
        'gameplay_verified':False,
    }


def package_evidence(dest):
    candidates=[p for p in (dest/'game.ipa',dest/'game.app.zip') if p.is_file() and not p.is_symlink()]
    if len(candidates)!=1:
        raise RuntimeError('Expected exactly one validated package')
    p=candidates[0]
    h=hashlib.sha256()
    size=0
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk);size+=len(chunk)
    if size==0:
        raise RuntimeError('Empty game package')
    return {'schema':1,'filename':p.name,'bytes':size,'sha256':h.hexdigest(),'gameplay_verified':False}


def write_report(path,data):
    # Exclusive creation: no overwrite of symlink or another build's report.
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,sort_keys=True,indent=2);f.write('\n')


def main():
    import sys
    root=job_root(os.environ)
    action=sys.argv[1]
    if action=='failure':
        root.mkdir(exist_ok=True)
        write_report(root/'failure-evidence.json',failure_evidence(root,os.environ))
    elif action=='package':
        dest=root/'deliverable'
        if dest.is_symlink() or not dest.is_dir():
            raise RuntimeError('Invalid package directory')
        write_report(dest/'package-integrity.json',package_evidence(dest))
    else:
        raise ValueError('Unknown evidence action')

if __name__=='__main__':main()
