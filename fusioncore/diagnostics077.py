"""Display actual probe evidence for the active host, not gameplay claims."""
import sys, json
from . import diagnostics076 as windows
from . import mac077 as mac


def snapshot(base):
    if sys.platform!='darwin':return windows.snapshot(base)
    slot,root,python=mac.locations(base)
    rows={'NXFusion game builder':('Source detected','good') if (root/'scripts/build_ipa_from_nsp.py').is_file() else ('Setup required','warn'), 'Expected engine revision':(mac.PIN[:12],'neutral')}
    for target,label in [('ios','iPhone compiler / link / Metal'),('mac-app','Mac compiler / link / Metal')]:
        try:
            rec=json.loads((slot/('preflight-'+target+'.json')).read_text());passed=rec.get('engine_pin')==mac.PIN and rec.get('target')==target and rec.get('compile_link_metal_passed') is True
        except (OSError,ValueError,AttributeError):passed=False
        rows[label]=('Passed (last check)','good') if passed else ('Not verified','neutral')
    rows['Independent C++ runtime']=('Partial implementation; separate from builder','neutral')
    rows['Gameplay']=('Not verified by tool checks','neutral')
    return rows,'Historical toolchain results; Check tools performs real probes.'


def run_check(base,log=print):
    if sys.platform!='darwin':return windows.run_check(base,log)
    mac.require_mac();slot,root,python=mac.locations(base)
    with mac.lock(slot):
        mac.verify(root)
        if not python.is_file():raise mac.BuildError('Run Setup Mac tools first.')
        env=mac.environment(python)
        for target in ('ios','mac-app'):mac.preflight(slot,env,log,target)
    return 'Mac and iOS compile/link/Metal passed. Gameplay untested.',str(slot)
