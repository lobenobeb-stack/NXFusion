"""Integrate Orion build diagnostics into the pinned NXFusion source installer."""
import argparse
import ast
from pathlib import Path
import os
import shutil
import tempfile
import sys
import inspect
import textwrap
import stability
import compat
import ipa_naming

PIN = "PIN = 'fcb0de9e603fc980a9439c10b64234a7ef4a151a'"
OLD_BRAND = '''def brand(path, s):
    from orion_layout import transform
    return transform(path, brand_legacy(path, s))'''
OLD_ACCEPT = '        accepted = [original, changed, brand_legacy(rel, original)]'
NEW_ACCEPT = '        accepted = [original, changed, brand_legacy(rel, original), brand_orion_base(rel, original)]'
UI_ANCHOR = '        self._galaxy_flush_log()\n        self._galaxy_stage_timer.stop()\n        self._refresh_stages()'
MODEL_ANCHOR = "        self.effective_work_dir = work_dir if has_work_dir else str(Path(base_dir if folder is not None else input_dir, f'{tid_hex}_build'))"

# Reuse the previous tested diagnostic classifier, embedded so the GUI has no
# new import/runtime dependency. Only count visible log signals, not raw paths.
DIAG_SOURCE = inspect.getsource(compat.diagnose).replace('def diagnose(lines):\n', 'def diagnose(lines):\n    import re\n', 1)
UI_CODE = '''
        try:
            def _nx_compat_summary(text):
''' + textwrap.indent(DIAG_SOURCE, '                ') + '''                lines = (line for line in text.splitlines()
                         if not line.startswith('[NXFusion Compatibility]'))
                counts = diagnose(lines)['signal_counts']
                signals = ', '.join(f'{k}={v}' for k, v in counts.items() if v)
                return ('[NXFusion Compatibility] Visible build log signals: '
                        + (signals or 'none detected')
                        + '; not a root-cause or gameplay verification.\\n')
            self._append_log('\\n' + _nx_compat_summary(self.log.toPlainText()))
            self._galaxy_flush_log()
        except Exception:
            # Diagnostics must never change the outcome of a real build.
            pass
'''
MODEL_CODE = '''
        if not mac_app:
            self.log('[NXFusion Compatibility] Texture preset: '
                     + ('legacy BC/ASTC fallback' if self.bc_on_cpu else 'engine defaults (native BC where supported)')
                     + '. No gameplay guarantee.\\n')
        if str(tid_hex).upper() == '040091C0232EE000':
            self.log('[NXFusion Compatibility] Persona 3 Reload retail candidate; '
                     'verify actual package, update, program and module IDs. '
                     'Provisional profiles are experimental.\\n')
'''
# Inject after the model's existing mac_app assignment (used by the added log).
MODEL_MARKER = "        mac_app = self.target == 'mac-app'\n" + MODEL_ANCHOR

def transform_desktop(rel, s):
    if rel.endswith('/ui.py'):
        if s.count(UI_ANCHOR) != 1:
            raise ValueError('Unexpected Orion UI completion hook')
        s = s.replace(UI_ANCHOR, UI_ANCHOR + '\n' + UI_CODE, 1)
        ast.parse(s)
    elif rel.endswith('/model.py'):
        if s.count(MODEL_MARKER) != 1:
            raise ValueError('Unexpected Orion model build hook')
        s = s.replace(MODEL_MARKER, MODEL_MARKER + '\n' + MODEL_CODE, 1)
        ast.parse(s)
    return s

# Include the hook implementation inside the installer, so no extra package
# imports are required in the upstream checkout or at GUI startup.
NEW_BRAND = '''def brand_orion_base(path, s):
    from orion_layout import transform
    return transform(path, brand_legacy(path, s))


def brand(path, s):
    s = brand_orion_base(path, s)
    if path.endswith('/ui.py'):
        anchor = ''' + repr(UI_ANCHOR) + '''
        if s.count(anchor) != 1:
            raise ValueError('Unexpected Orion UI completion hook')
        s = s.replace(anchor, anchor + '\\n' + ''' + repr(UI_CODE) + ''', 1)
        ast.parse(s)
    elif path.endswith('/model.py'):
        anchor = ''' + repr(MODEL_MARKER) + '''
        # Existing test fixtures contain no real build work-dir code.
        # Do not skip this on a real model: validate the known build signature.
        if s.count(anchor) != 1:
            raise ValueError('Unexpected Orion model build hook')
        s = s.replace(anchor, anchor + '\\n' + ''' + repr(MODEL_CODE) + ''', 1)
        ast.parse(s)
    return s'''

# Update fixture to exercise the actual model hook (the old tests intentionally
# use a very small model). Keep existing fixture assertions intact.
FIXTURE_OLD = '    def build(self):\\n        real_driver()\\n'
FIXTURE_NEW = '    def build(self):\\n' + MODEL_MARKER.replace('\n', '\\n') + '\\n        real_driver()\\n'

def replace_exact(s, old, new):
    if new in s: return s
    if s.count(old) != 1: raise ValueError('Source anchors differ; refusing to modify files.')
    return s.replace(old, new, 1)

def transform(source):
    if PIN not in source: raise ValueError('Expected pinned Orion v0.37.3 source.')
    source = stability.transform(source)
    source = replace_exact(source, OLD_BRAND, NEW_BRAND)
    source = replace_exact(source, OLD_ACCEPT, NEW_ACCEPT)
    ast.parse(source)
    return source

def transform_tests(source):
    source = replace_exact(source, FIXTURE_OLD, FIXTURE_NEW)
    ast.parse(source)
    return source

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo', type=Path)
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    paths = [(a.repo/'orion/install_nxfusion.py',transform),
             (a.repo/'orion/test_installer.py',transform_tests),
             (a.repo/'ci/orion_build.py',ipa_naming.build),
             (a.repo/'ci/test_orion_build.py',ipa_naming.tests),
             (a.repo/'.github/workflows/build.yml',ipa_naming.workflow)]
    pending=[]
    for path, fn in paths:
        if path.is_symlink(): raise ValueError('Refusing a symlink: '+str(path))
        old=path.read_text(encoding='utf-8'); new=fn(old)
        if old != new:
            backup=path.with_suffix(path.suffix+'.pre-integrated-compat')
            if backup.exists(): raise ValueError('Backup exists; refusing overwrite: '+str(backup))
            pending.append((path,backup,new))
    if a.check:
        print('Source anchors validated; no files changed. Pending:',len(pending));return
    for path,backup,new in pending:
        shutil.copy2(path,backup)
    for path,backup,new in pending:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',newline='\n',dir=path.parent,delete=False) as f:
            f.write(new); tmp=Path(f.name)
        try: os.replace(tmp,path)
        finally: tmp.unlink(missing_ok=True)
        print('Updated:',path,'Backup:',backup)
    print('Integrated source patch ready. Run Orion installer again to regenerate the GUI. No game built.')

if __name__ == '__main__':
    try: main()
    except (OSError, ValueError, SyntaxError) as exc: sys.exit(str(exc))
