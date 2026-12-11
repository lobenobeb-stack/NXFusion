"""Bounded local compiler selection. Only run executables from user-selected trusted folders."""
import os
import tempfile
from pathlib import Path
from .build import BuildError, dump_json
from .iosbuild import tool_path
from .toolprobe import probe

MAX_DIRS = 256
MAX_PAIRS = 8


def discover(roots):
    """Scan at most two child levels, retaining driver entry-point names."""
    dirs=[]; seen=set()
    for root in roots:
        root=tool_path(root)
        if not root.is_dir(): raise BuildError(f'Not a toolchain folder: {root}')
        pending=[(root,0)]
        while pending:
            d,depth=pending.pop(0)
            canonical=os.path.normcase(str(d.resolve()))
            if canonical in seen:continue
            if len(dirs)>=MAX_DIRS:raise BuildError('Too many folders; select a narrower trusted toolchain directory')
            seen.add(canonical);dirs.append(d)
            if depth<2:
                try:children=sorted((p for p in d.iterdir() if p.is_dir() and not p.is_symlink()),key=lambda p:(p.name.lower()!='bin',p.name.lower()))
                except OSError:continue
                pending.extend((p,depth+1) for p in children)
    def tools(names):
        result=[];seen=set()
        for d in dirs:
            for n in names:
                candidate=d/n;key=os.path.normcase(str(candidate))
                if key not in seen and candidate.is_file():
                    seen.add(key);result.append(candidate)
        return result
    cc=tools(('clang.exe','clang'));ld=tools(('ld64.lld.exe','ld64.lld'))
    pairs=[(c,l) for c in cc for l in ld]
    pairs.sort(key=lambda p:p[0].parent!=p[1].parent)
    return pairs[:MAX_PAIRS]


def select(roots,out,log=print,probe_fn=probe):
    pairs=discover(roots)
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='toolchain-selection-',dir=out))
    report={'schema':1,'status':'blocked','attempts':[],'selected':None,'scope':'freestanding iOS compile/link probe only','game_compiled':False,'device_tested':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s):f.write(s+'\n');f.flush();log(s)
        if not pairs:emit('[BLOCKED] No clang and ld64.lld pair found. Select the trusted LLVM installation folder (or its bin).')
        for i,(cc,ld) in enumerate(pairs,1):
            emit(f'[Candidate {i}/{len(pairs)}] {cc} | {ld}')
            item={'clang':str(cc),'linker':str(ld)}
            try:
                path,r=probe_fn(cc,ld,job,log=emit)
                item.update(status=r['status'],probe_dir=str(path),compile=r['compile'],link=r['link'],diagnosis=r.get('link_diagnosis'))
                if r['status']=='passed_requested_probes' and r['compile']==r['link']=='passed':
                    report['selected']={'clang':str(cc),'linker':str(ld)};report['status']='selected_probe_passed'
            except (OSError,ValueError,RuntimeError) as e:item.update(status='blocked',error=str(e))
            report['attempts'].append(item)
            dump_json(job/'selection-report.json',report)
            if report['selected']:emit('[SELECTED] Real iOS compile/link probe passed. SDK, Metal and game compilation still require testing.');break
        if not report['selected']:emit('[BLOCKED] No tested candidate passed; do not bypass iOS platform validation.')
        dump_json(job/'selection-report.json',report)
    return job,report
