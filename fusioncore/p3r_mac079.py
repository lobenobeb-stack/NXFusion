"""Opt-in, exact-build Persona 3 Reload startup experiment for the Mac backend.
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
HOOK = """# NXFusion: explicit iOS P3R experiment, exact executable identity only.
if NAME == 'main' and BUILD_ID == 'd6c415c3d1ff71490b10784f46ec5c2a':
    if UE_REGION is None:
        import fusion_p3r_gate
        UE_REGION, UE_REGION_REG, UE_REGION_X1, UE_REGION_CALL, ue_region_why = fusion_p3r_gate.find(bytes(IMG), TEXT_END, RO_OFF, DATA_OFF, BUILD_ID, ue_region)
    if UE_REGION is None:
        sys.exit(ue_region_why + '; P3R region matcher not verified; no experimental IPA')
    print('[NXFusion P3R] region gate verified by matcher (device execution untested)')
""" + ANCHOR


def selected(target, title, version, profile, pin, env=None):
    env = os.environ if env is None else env
    value = env.get('NXFUSION_P3R_EXPERIMENT', 'false').strip().lower()
    if value in ('', '0', 'false'): return False
    if value not in ('1', 'true'): raise ValueError('Invalid P3R experiment setting')
    if (target, title, version, pin) != ('ios', TITLE, VERSION, PIN):
        raise ValueError('P3R experiment requires iOS, exact registered title/version and reviewed Mac pin')
    actual = profile['builds'][version]['modules'].get('main', '')
    if actual.lower() != BUILD: raise ValueError('P3R profile executable identity differs')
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
        raise ValueError('P3R experiment requires clean reviewed engine source')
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
        patched = rewrite(original)
        patch.write_bytes(patched)
        with target.open('xb') as f: f.write(gate)
        report['p3r_experiment'] = {'mode':'exact_build_region_gate','build_id':BUILD,
            'source_pin':pin,'patch_sha256':hashlib.sha256(patched).hexdigest(),
            'gate_sha256':hashlib.sha256(gate).hexdigest(),'device_verified':False,
            'shader_mode':'full','gpu_memory_fix':False}
        emit('[P3R] Isolated source experiment; full shaders; new private work directory; device test required')
        yield clone
