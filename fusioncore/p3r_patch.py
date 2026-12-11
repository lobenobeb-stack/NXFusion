"""Install narrowly scoped P3R experiment in a clean, pinned local runtime branch."""
import hashlib, json, subprocess, os, sys
from pathlib import Path
from .engine import status, PIN, EngineError
from .p3r_gate import BUILD

REL='dm/tools/patch_nso.py'
GATE='dm/tools/fusion_p3r_gate.py'
OLD="if UE_REGION is not None: print(f'{NAME}: {ue_region_why}')"
NEW="""# NXFusion v0.43: exact-build experimental fallback, never a generic bypass.
if NAME == 'main' and BUILD_ID == 'd6c415c3d1ff71490b10784f46ec5c2a' and UE_REGION is None:
    import fusion_p3r_gate
    UE_REGION, UE_REGION_REG, UE_REGION_X1, UE_REGION_CALL, ue_region_why = fusion_p3r_gate.find(bytes(IMG), TEXT_END, RO_OFF, DATA_OFF, BUILD_ID, ue_region)
    if UE_REGION is None:
        sys.exit(ue_region_why + '; no experimental P3R game IPA produced')
if UE_REGION is not None: print(f'{NAME}: {ue_region_why}')"""

def rewrite(raw):
    # Preserve LF bytes; shader chain provenance must be reproducible.
    old=OLD.encode();new=NEW.encode()
    if raw.count(old)!=1 or b'fusion_p3r_gate' in raw:
        raise EngineError('Unexpected upstream matcher anchor; no patch installed')
    return raw.replace(old,new,1)

def install(root,log=print):
    root=Path(root).resolve(); info=status(root)
    if info['head']!=PIN or info['dirty'] or not info['branch'].startswith('nxfusion/runtime-'):
        raise EngineError('Use a clean NXFusion runtime branch at the reviewed pin, not your original checkout or a modified engine')
    target=root/REL;gate=root/GATE
    if gate.exists() or not target.is_file():raise EngineError('Unexpected runtime file layout')
    original=target.read_bytes()
    expected=subprocess.check_output(['git','-C',str(root),'show',f'{PIN}:{REL}'])
    if original!=expected:raise EngineError('Runtime file bytes differ from reviewed commit; check line endings')
    patched=rewrite(original);gate_data=Path(__file__).with_name('p3r_gate.py').read_bytes()
    compile(patched,str(target),'exec');compile(gate_data,str(gate),'exec')
    # Write new module exclusively; roll back if the source update fails.
    with gate.open('xb') as f:f.write(gate_data)
    temp=target.with_name(target.name+'.fusion-tmp')
    if temp.exists():
        gate.unlink()
        raise EngineError('Temporary patch file exists; not overwriting')
    try:
        with temp.open('xb') as f:f.write(patched)
        os.replace(temp,target)
    except Exception:
        gate.unlink(missing_ok=True);temp.unlink(missing_ok=True);raise
    log('[Experiment] P3R gate fallback installed in runtime source; exact build only; no original game files changed')
    return {'status':'experimental_source_patch_installed','build_id':BUILD,'source':REL,'sha256_before':hashlib.sha256(original).hexdigest(),'sha256_after':hashlib.sha256(patched).hexdigest(),'game_tested':False}


def preflight(root,module,out,log=print):
    """Check the proposed source gate against the exact original module without
    writing to the source tree or executing guest code. A match is not a build.
    """
    import tempfile
    from .build import load_module,dump_json
    from .__main__ import survey
    root=Path(root).resolve();module=Path(module).resolve();out=Path(out).resolve()
    info=status(root)
    if info['head']!=PIN or info['dirty']:
        raise EngineError('Use a clean trusted checkout at the reviewed pin for preflight')
    if survey(module)['build_id'][:32].lower()!=BUILD:
        raise EngineError('P3R exact executable build ID mismatch')
    matcher=root/'dm/tools/ue_region.py'
    if not matcher.is_file() or matcher.read_bytes()!=subprocess.check_output(['git','-C',str(root),'show',f'{PIN}:dm/tools/ue_region.py']):
        raise EngineError('Unreviewed upstream matcher bytes')
    out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='p3r-check-',dir=out))
    from .memory_budget import p3r_documented_budget
    report={'documented_memory_budget':p3r_documented_budget(),'status':'blocked','build_id':BUILD,'source_commit':PIN,'game_tested':False,'source_modified':False,'stage':'raw_module_preflight'}
    try:
        with tempfile.TemporaryDirectory(prefix='fusion-p3r-image-') as t:
            decoded=Path(t)/'decoded';meta=load_module(module,decoded,log)
            if meta['build_id'][:32].lower()!=BUILD:raise EngineError('Executable changed during preflight')
            report['module_sha256']=meta['sha256']
            seg=meta['segments']
            # Isolate imports from GUI process; no bytecode writes to the reference checkout.
            code='''import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1]);sys.path.insert(0,sys.argv[2])
import ue_region
from fusioncore.p3r_gate import find
img=Path(sys.argv[3]).read_bytes()
result=find(img,*map(int,sys.argv[4:7]),sys.argv[7],ue_region)
print(json.dumps(result))
'''
            r=subprocess.run([sys.executable,'-I','-B','-c',code,str(root/'dm/tools'),str(Path(__file__).resolve().parent.parent),str(decoded/'image.bin'),str(seg[0]['size']),str(seg[1]['virtual_offset']),str(seg[2]['virtual_offset']),BUILD],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
            if r.returncode:raise EngineError('Matcher process failed: '+r.stderr[-2000:])
            off,reg,mov,call,why=json.loads(r.stdout.strip().splitlines()[-1])
            report.update(gate_offset=off,register=reg,propagation_offset=mov,call_offset=call,reason=why)
            if off is not None:report['status']='candidate_match_only'
            log('[P3R preflight] '+str(why))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,IndexError) as exc:
        report['reason']=str(exc);log('[P3R preflight blocked] '+str(exc))
    dump_json(job/'p3r-preflight.json',report)
    return job,report
