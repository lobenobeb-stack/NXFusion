"""Diagnostics for the installed NXFusion v0.76 game-building backend.
Historical probes are evidence of tool readiness only, not device gameplay.
No network, setup, or engine changes are performed by opening this page.
"""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from . import next_windows as backend
from .build import BuildError

PROBES = {
    'iPhoneOS SDK': 'ios_sdk',
    'Apple Metal tools': 'metal',
    'ARM64 cross-compiler': 'probe_compile',
    'Mach-O linker': 'probe_link',
    'Metal shader compilation': 'probe_metal',
}


def read_report(path):
    try:
        if path.stat().st_size > 4 * 1024 * 1024:
            return None
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, UnicodeError):
        return None


def latest_report(base, slot):
    paths = [slot / 'diagnostics-report.json']
    paths.extend((Path(base) / 'tool-setup-history').glob('setup-*/setup-report.json'))
    candidates = []
    for path in paths:
        report = read_report(path)
        if report is None or report.get('adapter_pin') != backend.PIN:
            continue
        try:
            candidates.append((path.stat().st_mtime, path, report))
        except OSError:
            continue
    return max(candidates, key=lambda x: x[0], default=None)


def valid_rows(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get('id'), str) or r.get('state') not in ('ok', 'missing', 'wrong') or type(r.get('required')) is not bool for r in rows):
        return {}
    by_id = {r['id']: r for r in rows}
    return by_id if len(by_id) == len(rows) else {}


def snapshot(base):
    slot, checkout, python = backend.locations(base)
    root = checkout / 'engine'
    try:
        pin = (checkout / '.upstream-ref').read_text(encoding='utf-8').strip()
    except (OSError, UnicodeError):
        pin = None
    present = (root / 'scripts/build_ipa_from_nsp.py').is_file() and python.is_file() and pin == backend.UPSTREAM
    rows = {'NXFusion game builder': ('Installed (source detected)', 'good') if present else ('Setup incomplete / not detected', 'warn'),
            'Expected engine revision': (backend.UPSTREAM[:12], 'neutral'),
            'Expected adapter revision': (backend.PIN[:12], 'neutral')}
    rows.update({label: ('No current probe report', 'neutral') for label in PROBES})
    rows['Toolchain readiness'] = ('Not checked for this engine', 'neutral')
    rows['Independent C++ runtime'] = ('Partial implementation; separate from builder', 'neutral')
    rows['iPhone gameplay'] = ('Not verified by tool checks', 'neutral')
    note = 'Use Check tools to run the real Windows toolchain probes. No game build is started.'
    last = latest_report(base, slot) if present else None
    if last:
        ts, path, record = last
        checked = datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')
        note = 'Last recorded check: ' + checked + '. Historical results, not a live device test.'
        config = slot / 'toolchain.json'
        try:
            stale = config.is_file() and config.stat().st_mtime > ts
        except OSError:
            stale = True
        if stale:
            rows['Toolchain readiness'] = ('Configuration changed; recheck required', 'warn')
            note += ' SDK/Metal configuration has changed since the check.'
        else:
            probes = valid_rows(record.get('checks'))
            for label, key in PROBES.items():
                p = probes.get(key)
                if p:
                    state = p['state']
                    kind = 'good' if state == 'ok' else 'warn'
                    text = ('Passed (last check)' if key.startswith('probe_') else 'Detected (last check)') if state == 'ok' else ('Missing (last check)' if state == 'missing' else 'Failed (last check)')
                    rows[label] = (text, kind)
            try:
                if record.get('status') != 'toolchain_preflight_passed' or not probes:
                    raise BuildError('No successful check')
                backend.validate_probes(list(probes.values()), 0)
                if any(probes.get(k, {}).get('state') != 'ok' for k in PROBES.values()):
                    raise BuildError('Required evidence absent')
                rows['Toolchain readiness'] = ('Passed (last check)', 'good')
            except BuildError:
                rows['Toolchain readiness'] = ('Last check incomplete / failed', 'warn')
    return rows, note


def run_check(base, log=print):
    """Explicit check only. Never sync or install; refuse while the build lock is held."""
    if sys.platform != 'win32':
        raise BuildError('The integrated Windows toolchain check requires Windows.')
    slot, checkout, python = backend.locations(base)
    if not python.is_file() or not checkout.is_dir():
        raise BuildError('Run Build → Setup all tools first.')
    with backend.lock(slot):
        record = {'schema': 1, 'adapter_pin': backend.PIN, 'status': 'failed', 'gameplay_verified': False}
        try:
            root = backend.verify(checkout)
            record['engine_head'] = backend.git(root, 'rev-parse', 'HEAD')
            env = backend.environment(slot, checkout, python)
            log('Checking installed engine, ARM64 compiler, Mach-O linker and Metal shader compiler.')
            result = subprocess.run([str(python), '-m', 'nspb_qt.win.doctor', '--json'], cwd=checkout/'frontend-qt', env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, timeout=1200, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            log(result.stdout)
            if result.stderr:
                log(result.stderr)
            parsed = json.loads(result.stdout)
            if not valid_rows(parsed):
                raise BuildError('Invalid toolchain report.')
            record['checks'] = parsed
            backend.validate_probes(parsed, result.returncode)
            if any(valid_rows(parsed).get(k,{}).get('state')!='ok' for k in PROBES.values()):
                raise BuildError('Required SDK/Metal evidence missing.')
            record['status'] = 'toolchain_preflight_passed'
            return 'Toolchain checks passed. IPA compilation and gameplay are separate.', str(slot)
        except Exception as exc:
            record['error'] = str(exc)
            raise BuildError('Toolchain check failed: '+str(exc)) from exc
        finally:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=slot, delete=False) as f:
                name = Path(f.name)
                json.dump(record, f, indent=2)
            try:
                os.replace(name, slot/'diagnostics-report.json')
            finally:
                name.unlink(missing_ok=True)
