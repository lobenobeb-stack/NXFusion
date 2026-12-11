"""Automatic exact-build Persona 3 Reload compatibility route for the Mac backend.
Uses an isolated local source checkout; never changes the canonical engine or input.
"""
import contextlib
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

TITLE = '040091C0232EE000'
VERSION = 'v262144'
BUILD = 'd6c415c3d1ff71490b10784f46ec5c2a'
PIN = '43ff3b7906a5ae50da814c356bb4013a167a0115'
REL = 'dm/tools/patch_nso.py'
GATE = 'dm/tools/fusion_p3r_gate.py'
ANCHOR = "if UE_REGION is not None: print(f'{NAME}: {ue_region_why}')"
HOOK = """# NXFusion: iOS P3R compatibility route, exact executable identity only.
if NAME == 'main' and BUILD_ID == 'd6c415c3d1ff71490b10784f46ec5c2a':
    if UE_REGION is None:
        import fusion_p3r_gate
        UE_REGION, UE_REGION_REG, UE_REGION_X1, UE_REGION_CALL, ue_region_why = fusion_p3r_gate.find(bytes(IMG), TEXT_END, RO_OFF, DATA_OFF, BUILD_ID, ue_region)
    if UE_REGION is None:
        sys.exit(ue_region_why + '; P3R region matcher not verified; no validated IPA')
    if UE_REGION_REG not in range(1, 29) or UE_REGION_REG == 18 or UE_REGION_CALL not in (0x1825f00, 0x1825f04):
        sys.exit('[RED] P3R region gate is outside the reviewed register/call-site contract')
    print('[NXFusion P3R] region gate identified; device execution untested')
""" + ANCHOR


def selected(target, title, version, profile, pin, env=None):
    # Automatic for the exact iOS profile only. Other games and Mac builds unchanged.
    if target != 'ios' or title != TITLE:
        return False
    if version != VERSION or pin != PIN:
        raise ValueError('P3R iOS requires the reviewed registered version and engine pin')
    actual = profile['builds'][version]['modules'].get('main', '')
    if actual.lower() != BUILD:
        raise ValueError('P3R profile executable identity differs')
    return True


def rewrite(raw):
    old = ANCHOR.encode('utf-8')
    if raw.count(old) != 1 or b'fusion_p3r_gate' in raw:
        raise ValueError('Unexpected region matcher source; no patch installed')
    new = raw.replace(old, HOOK.encode('utf-8'), 1)
    compile(new, REL, 'exec')
    return new


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True, encoding='utf-8', stderr=subprocess.STDOUT).strip()


@contextlib.contextmanager
def engine(root, job, active, report, emit=print, *, pin=PIN, gate_file=None):
    if not active:
        yield root
        return
    root = Path(root).resolve(strict=True)
    if git(root, 'rev-parse', 'HEAD') != pin or git(root, 'status', '--porcelain', '--untracked-files=no'):
        raise ValueError('P3R compatibility route requires clean reviewed engine source')
    gate_file = Path(gate_file) if gate_file else Path(__file__).with_name('p3r_gate.py')
    gate = gate_file.read_bytes()
    compile(gate, GATE, 'exec')
    with tempfile.TemporaryDirectory(prefix='p3r-engine-', dir=job) as temp:
        clone = Path(temp) / 'engine'
        # Local shared clone: reads canonical Git objects, separate checkout/index.
        subprocess.run(['git','clone','--quiet','--shared','--no-checkout',str(root),str(clone)],check=True)
        git(clone,'config','core.autocrlf','false')
        git(clone,'checkout','--detach',pin)
        if git(clone,'rev-parse','HEAD') != pin or git(clone,'status','--porcelain','--untracked-files=no'):
            raise ValueError('Isolated source checkout differs from reviewed revision')
        patch = clone / REL
        target = clone / GATE
        if patch.is_symlink() or target.exists() or target.is_symlink():
            raise ValueError('Unexpected P3R overlay layout')
        original = patch.read_bytes()
        reviewed = subprocess.check_output(['git','-C',str(root),'show',pin+':'+REL])
        if original != reviewed: raise ValueError('Isolated source bytes differ')
        patched = rewrite(original) + ("\n# NXFusion gate SHA256: " + hashlib.sha256(gate).hexdigest() + "\n").encode("ascii")
        patch.write_bytes(patched)
        with target.open('xb') as f: f.write(gate)
        report['p3r_compatibility'] = {'mode':'exact_build_region_gate','build_id':BUILD,
            'source_pin':pin,'patch_sha256':hashlib.sha256(patched).hexdigest(),
            'gate_sha256':hashlib.sha256(gate).hexdigest(),'device_verified':False,
            'shader_mode':'full','gpu_memory_fix':False, 'rewrite_verified':False, 'status':'device_validation_pending'}
        emit('[P3R] Isolated compatibility source; full shaders; new private work directory; device test required')
        yield clone


def configure(cmd, env, active):
    """Require full shaders and no external ExeFS mods for this exact build."""
    if not active:
        return cmd, env
    env = dict(env)
    env.pop('DM_EXEFS_PATCHES', None)
    return [*cmd, '--no-seen-shaders'], env


def _table(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32*1024*1024:
        raise ValueError('Missing or invalid P3R rewrite evidence: '+path.name)
    return path.read_text(encoding='utf-8').splitlines()


def verify_rewrite(cache, report):
    """Check actual upstream rewriter output, not just a successful subprocess."""
    root = Path(cache)/('patched_'+VERSION)
    if root.is_symlink():
        raise ValueError('Invalid P3R rewrite directory')
    fixups = _table(root/'main.fixups.tsv')
    obs = _table(root/'main.obs.tsv')
    returns = [x.split('\t',1)[1] for x in fixups if x.startswith('# UE_REGION_RET\t')]
    if len(returns) != 1 or int(returns[0],16) not in (0x1825f04,0x1825f08):
        raise ValueError('P3R region reservation return address not verified')
    if [x for x in obs if x.startswith('# BUILD_ID\t')] != ['# BUILD_ID\t'+BUILD]:
        raise ValueError('P3R rewrite build identity differs')
    gates = []
    for line in obs:
        if not line or line.startswith('#'): continue
        fields = line.split('\t',3)
        if len(fields) != 4: raise ValueError('Malformed observation row')
        off, oid = int(fields[0],16), int(fields[1],10)
        if oid & 255 == 26: gates.append((off,oid>>8))
    call = int(returns[0],16)-4
    if len(gates) != 1:
        raise ValueError('P3R requires exactly one emitted UE region observation gate')
    off, reg = gates[0]
    if off%4 or not call-64 <= off < call or reg not in range(1,29) or reg==18:
        raise ValueError('P3R emitted region gate is outside reviewed bounds')
    report['p3r_compatibility'].update(rewrite_verified=True, region_gate_offset=hex(off),
        region_return_address=returns[0], region_register=reg,
        status='device_validation_pending')
    return report['p3r_compatibility']
