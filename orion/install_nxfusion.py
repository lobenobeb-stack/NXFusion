"""Fetch a pinned NX2Apple source checkout and apply narrowly scoped NXFusion desktop branding."""
from __future__ import annotations
import argparse, ast, os, subprocess, sys, time, json, tempfile, hashlib
from pathlib import Path

PIN = 'fcb0de9e603fc980a9439c10b64234a7ef4a151a'
URL = 'https://github.com/LNPANDY/NX2Apple.git'
BASE = Path(__file__).resolve().parent
ROOT = BASE / 'NXFusion-source'
VENV = BASE / '.gui-venv'


def call(args, cwd=None, env=None, timeout=None):
    print('> ' + subprocess.list2cmdline([str(x) for x in args]), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True, timeout=timeout)


def git(root, *args, capture=False):
    cmd = ['git', '-C', str(root), *args]
    if capture:
        return subprocess.check_output(cmd, stderr=subprocess.PIPE).decode('utf-8').strip()
    call(cmd)


def checkout(root, url=URL, pin=PIN):
    root = Path(root)
    if not root.exists():
        root.mkdir(parents=True)
    if not (root / '.git').is_dir():
        if any(root.iterdir()):
            raise RuntimeError(f'Refusing to overwrite existing non-Git folder {root}')
        git(root, 'init')
        git(root, 'config', 'core.autocrlf', 'false')
        git(root, 'remote', 'add', 'origin', url)
    if git(root, 'remote', 'get-url', 'origin', capture=True) != url:
        raise RuntimeError('Existing repository has a different origin; no files overwritten.')
    def has_commit():
        return subprocess.run(['git','-C',str(root),'cat-file','-e',pin+'^{commit}'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode == 0
    if not has_commit():
        env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
        for attempt in range(1,4):
            try:
                call(['git','-C',root,'-c','http.version=HTTP/1.1','fetch','--depth=1','--no-tags','--progress','origin',pin],env=env)
                if has_commit(): break
                raise RuntimeError('Fetch did not contain the requested revision')
            except (subprocess.CalledProcessError, RuntimeError):
                if attempt == 3: raise
                print(f'Download failed; retry {attempt+1}/3',flush=True); time.sleep(2)
    try:
        current = git(root,'rev-parse','--verify','HEAD',capture=True)
    except subprocess.CalledProcessError:
        current = None
    if current != pin:
        if current is not None:
            raise RuntimeError('Existing checkout has a different revision; use a fresh installation folder.')
        git(root,'checkout','--detach',pin)
    if git(root,'rev-parse','HEAD',capture=True) != pin:
        raise RuntimeError('Revision verification failed')


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous branding anchor: '+old)
    return s.replace(old,new,1)


def method_body(s, name, body):
    tree=ast.parse(s)
    matches=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name]
    if len(matches)!=1: raise ValueError('Missing or ambiguous method '+name)
    n=matches[0]
    start=n.body[0].lineno-1
    lines=s.splitlines(keepends=True)
    return ''.join(lines[:start]+[body+'\n']+lines[n.end_lineno:])


def brand_old(path, s):
    if path.endswith('/__main__.py'):
        s=once(s,"app.setApplicationDisplayName('NX2Apple')","app.setApplicationDisplayName('NXFusion')")
        s=once(s,"SetCurrentProcessExplicitAppUserModelID('nxnative.nx2apple.launcher')","SetCurrentProcessExplicitAppUserModelID('nxfusion.desktop.launcher')")
    elif path.endswith('/ui.py'):
        s=once(s,"self.setWindowTitle(f'NX2Apple v{APP_VERSION}')","self.setWindowTitle(f'NXFusion v0.37.3 Beta — based on NX2Apple {APP_VERSION}')")
        s=once(s,"self.title_label = QLabel('NX2Apple')","self.title_label = QLabel('NXFusion')")
        s=once(s,"self.title_label.setMinimumWidth(0)","self.title_label.setMinimumWidth(0)\n        self.title_label.setToolTip('NXFusion desktop fork • based on NX2Apple / nxnative (MIT)')")
    elif path.endswith('/model.py'):
        s=once(s,"QSettings('NS Port Builder', 'NSPortBuilder')","QSettings('NXFusion', 'NXFusion0373')")
        s=method_body(s,'check_app_update',"        self.app_update_status = 'NXFusion: use a new branded source release to update.'\n        self.repoChanged.emit()")
        s=method_body(s,'perform_app_update',"        self.check_app_update(silent=False)")
        s=method_body(s,'update_repo',"        self.log('NXFusion source revision is pinned; install a newer branded release to update.\\n')\n        self.repoChanged.emit()")
    else: raise ValueError('Unknown branding target')
    ast.parse(s)
    return s


GALAXY_PALETTE = {
    'BG': '#0b0d19', 'SURFACE': '#111629', 'CARD': '#192039',
    'SURFACE_RAISED': '#202844', 'CARD_HOVER': '#293353', 'BORDER': '#343e63',
    'TEXT': '#f2f3ff', 'MUTED': '#b4bfdc', 'FAINT': '#8a96b7',
    'PATH': '#9aa9ce', 'HINT': '#aab9df', 'ACCENT': '#b5a1ff',
    'ACCENT_HOVER': '#c4b7ff', 'ACCENT_PRESSED': '#9581ed',
    'ACCENT_DISABLED': '#33334e', 'ACCENT_INK': '#111329',
    'BTN': '#202740', 'BTN_HOVER': '#303a5d', 'BTN_PRESSED': '#39466d',
    'BTN_EDGE': '#3a466e', 'FIELD': '#141b30', 'TRACK': '#2a3453',
}

UI_INIT = "        # NXFusion Galaxy: coalesce GUI work, never the build stream.\n        self._galaxy_pending_log = []\n        self._galaxy_log_timer = QTimer(self)\n        self._galaxy_log_timer.setSingleShot(True)\n        self._galaxy_log_timer.timeout.connect(self._galaxy_flush_log)\n        self._galaxy_stage_timer = QTimer(self)\n        self._galaxy_stage_timer.setSingleShot(True)\n        self._galaxy_stage_timer.timeout.connect(self._refresh_stages)\n"

LOG_METHODS = '''    def _append_log(self, s: str) -> None:
        self._galaxy_pending_log.append(s)
        if not self._galaxy_log_timer.isActive():
            self._galaxy_log_timer.start(100)
        # Keep warning detection immediate, as in the original builder.
        reason = stale_reason(s)
        if reason and not getattr(self, '_stale_shaders_shown', False):
            self._stale_shaders_shown = True
            self._show_stale_shader_banner(reason)

    def _galaxy_flush_log(self) -> None:
        if not self._galaxy_pending_log:
            return
        self._galaxy_log_timer.stop()
        pending, self._galaxy_pending_log = self._galaxy_pending_log, []
        bar = self.log.verticalScrollBar()
        follow = bar.maximum() - bar.value() <= 4
        old_scroll = bar.value()
        c = self.log.textCursor()
        c.movePosition(c.MoveOperation.End)
        c.insertText(''.join(pending))
        if follow:
            self.log.setTextCursor(c)
            self.log.ensureCursorVisible()
        else:
            bar.setValue(old_scroll)

    def _galaxy_schedule_stages(self) -> None:
        if not self._galaxy_stage_timer.isActive():
            self._galaxy_stage_timer.start(120)
'''


def brand(path, s):
    if path.endswith('/style.py'):
        import re
        for token, value in GALAXY_PALETTE.items():
            pattern = rf"(?m)^{token} = '[^']+'"
            s, count = re.subn(pattern, f"{token} = '{value}'", s)
            if count != 1:
                raise ValueError('Missing or ambiguous palette token: '+token)
        s=once(s, 'QProgressBar::chunk {{\n    background: {ACCENT};', 'QProgressBar::chunk {{\n    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9575ff, stop:1 #62bfff);')
        s=s.replace('rgba(255, 240, 214,', 'rgba(181, 161, 255,')
        ast.parse(s)
        return s
    s = brand_old(path,s)
    if path.endswith('/ui.py'):
        s=once(s,"self.title_label.setStyleSheet('font-size: 16pt; font-weight: 800; color: #ffffff;')", "self.title_label.setStyleSheet('font-size: 17pt; font-weight: 800; color: #c4b7ff;')")
        s=once(s,"self.title_label.setToolTip('NXFusion desktop fork • based on NX2Apple / nxnative (MIT)')", "self.title_label.setToolTip('NXFusion Galaxy • v0.37.3 Beta • based on NX2Apple / nxnative (MIT)')")
        s=once(s,"        # Connect model signals (tracked so closeEvent breaks Python bound-method cycles cleanly)", UI_INIT+"\n        # Connect model signals (tracked so closeEvent breaks Python bound-method cycles cleanly)")
        s=once(s,"('stagesChanged', self._refresh_stages),", "('stagesChanged', self._galaxy_schedule_stages),")
        # Replace only the original append method, keeping diagnostic detection.
        tree=ast.parse(s)
        n=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_append_log']
        if len(n)!=1: raise ValueError('Unexpected log method')
        n=n[0]; lines=s.splitlines(keepends=True)
        s=''.join(lines[:n.lineno-1])+LOG_METHODS+'\n'+''.join(lines[n.end_lineno:])
        for sig in ["def _copy_log(self) -> None:", "def _export_log(self) -> None:", "def _copy_diagnostics(self) -> None:", "def _on_finished(self, ok: bool, note: str) -> None:", "def closeEvent(self, event) -> None:"]:
            s=once(s, '    '+sig, '    '+sig+'\n        self._galaxy_flush_log()')
        s=once(s, '    def closeEvent(self, event) -> None:\n        self._galaxy_flush_log()', '    def closeEvent(self, event) -> None:\n        self._galaxy_flush_log()\n        self._galaxy_stage_timer.stop()')
        s=once(s,"    def _refresh_stages(self) -> None:\n        while", "    def _refresh_stages(self) -> None:\n        signature = tuple((st.name, st.state, st.detail) for st in self.m.stages)\n        self._refresh_progress_visibility()\n        if signature == getattr(self, '_galaxy_stage_signature', None):\n            self._refresh_activity_bar()\n            return\n        self._galaxy_stage_signature = signature\n        while")
        # The original window title retains provenance in the tooltip instead.
        s=once(s,"NXFusion v0.37.3 Beta — based on NX2Apple {APP_VERSION}","NXFusion v0.37.3 Beta · Galaxy")
    ast.parse(s)
    return s


# Preserve the exact previous patch for safe in-place upgrades.
brand_galaxy = brand

WORKSPACE = """        self.nebula_band = QFrame()
        self.nebula_band.setObjectName('nebulaBand')
        band = QHBoxLayout(self.nebula_band)
        band.setContentsMargins(24, 10, 24, 10)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(2)
        heading = QLabel('NEBULA  /  NATIVE WORKSPACE')
        heading.setObjectName('nebulaHeading')
        desc = QLabel('Your library. Your builds. One workspace.')
        desc.setObjectName('nebulaSubtitle')
        brand_col.addWidget(heading)
        brand_col.addWidget(desc)
        band.addLayout(brand_col)
        band.addStretch(1)
        platform_tag = QLabel('APPLE SILICON  ·  MAC + iOS' if pu.IS_MAC else 'WINDOWS  ·  iOS BUILDER')
        platform_tag.setObjectName('nebulaPlatform')
        band.addWidget(platform_tag)
        root_col.addWidget(self.nebula_band)
"""

STAGE_METHOD = """        self._refresh_progress_visibility()
        stages = list(self.m.stages)
        names = tuple(st.name for st in stages)
        # Build widgets only when the ordered stage names change; ordinary progress
        # updates reuse the existing labels and dots instead of reallocating a layout.
        if names != getattr(self, '_nebula_stage_names', None):
            while self.stages_col.count():
                item = self.stages_col.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.hide()
                    widget.deleteLater()
            self._nebula_stage_names = names
            self._nebula_stage_rows = []
            for st in stages:
                w = QWidget()
                row = QHBoxLayout(w)
                row.setContentsMargins(0, 3, 0, 3)
                row.setSpacing(10)
                dot = _dot(style.NEUTRAL_DOT)
                row.addWidget(dot)
                name = QLabel(st.name)
                name.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
                row.addWidget(name)
                detail = ElidedLabel('', elide_mode=Qt.ElideMiddle,
                                     alignment=Qt.AlignRight | Qt.AlignVCenter)
                detail.setObjectName('mono')
                row.addWidget(detail, 1)
                self.stages_col.addWidget(w)
                self._nebula_stage_rows.append([dot, name, detail, None])
        for st, row in zip(stages, self._nebula_stage_rows):
            dot, name, detail, previous = row
            if previous != st.state:
                color = {'done': style.GREEN, 'running': style.AMBER,
                         'failed': style.RED}.get(st.state, style.NEUTRAL_DOT)
                dot.setStyleSheet(f'background: {color}; border-radius: 4px;')
                name.setStyleSheet('font-weight: 700;' if st.state == 'running' else
                                   f'color: {style.MUTED};' if st.state != 'done' else '')
                row[3] = st.state
            value = st.detail if st.state == 'running' else ''
            if detail.text() != value:
                detail.setText(value)
        self._refresh_activity_bar()"""

NEBULA_STYLE = """QFrame#nebulaBand {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #26204d, stop:0.55 #192a48, stop:1 #102033);
    border: 1px solid #343e63;
    border-radius: 10px;
}}
QLabel#nebulaHeading {{ color: #e6dcff; font-size: 11pt; font-weight: 800; }}
QLabel#nebulaSubtitle {{ color: #b4bfdc; font-size: 9pt; }}
QLabel#nebulaPlatform {{ color: #9ddcff; font-size: 9pt; font-weight: 700; }}
"""


def brand(path, s):
    s = brand_galaxy(path, s)
    if path.endswith('/style.py'):
        s = once(s, 'QFrame#topBar {{', NEBULA_STYLE + '\nQFrame#topBar {{')
    elif path.endswith('/ui.py'):
        s = once(s, '        root_col.setContentsMargins(0, 0, 0, 0)',
                 '        root_col.setContentsMargins(10, 6, 10, 8)')
        s = once(s, '        root_col.setSpacing(0)', '        root_col.setSpacing(6)')
        s = once(s, '        root_col.addWidget(self.top_bar)\n',
                 '        root_col.addWidget(self.top_bar)\n' + WORKSPACE)
        s = once(s, 'NXFusion v0.37.3 Beta · Galaxy', 'NXFusion v0.37.3 Beta · Nebula')
        s = method_body(s, '_refresh_stages', STAGE_METHOD)
        # Flush the latest stage state when a job finishes, even if timer is pending.
        s = once(s, '    def _on_finished(self, ok: bool, note: str) -> None:\n        self._galaxy_flush_log()',
                 '    def _on_finished(self, ok: bool, note: str) -> None:\n        self._galaxy_flush_log()\n        self._galaxy_stage_timer.stop()\n        self._refresh_stages()')
    elif path.endswith('/model.py'):
        s = once(s, "self.target = 'ios'   # 'ios' (an IPA) or 'mac-app' (a double-clickable Mac app; macOS only)",
                 "self.target = 'mac-app' if pu.IS_MAC else 'ios'   # NXFusion native Mac default; iOS target still available")
    ast.parse(s)
    return s


# Keep the previous edition's transformations so an installed Nebula can be
# upgraded without discarding game data or overwriting unrelated local edits.
brand_nebula = brand

ENV_REL = 'frontend-qt/nspb_qt/l10n.py'
EN_REL = 'frontend/l10n/en.json'
LEGACY_ENV = ('DM_TEX_BC_CPU=1\n'
              'DM_NO_BC_ASTC=all\n'
              'DM_BC6H_RGB9E5=1\n'
              'DM_NVN_TEX_MIP_SKIP=1\n')
# Exact files already present in the pinned NX2Apple tree. Verify the complete
# series as well as each dependency; do not apply these a second time.
ENGINE_PATCHES = {
    'patches/0038-bc-cpu-decode.patch': '88bceb5b81eb5ffae68089e968a6cc89d54b5f17',
    'patches/0081-gfx-gpu-bc-to-astc-4x4-transcode.patch': '30b32a61d0c234ef1a69074fbb7bd8805170d846',
    'patches/0055-gfx-adaptive-ios-memory-pressure-convergence.patch': 'c042752cb5f874728b4544a15ef672486eb29a4b',
    'patches/0056-gfx-add-dm-nvn-tex-mip-skip-static-texture-mip.patch': '8cd6062df16de7220bcaf692f14011df00163fbc',
    'patches/series': '8fc50614d0f9b7462ecdb5fad1059abef2470f38',
}


def git_blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def verify_legacy_sources(root):
    for rel, sha in ENGINE_PATCHES.items():
        if not (root/rel).is_file() or git_blob((root/rel).read_bytes()) != sha:
            raise RuntimeError(f'Pinned legacy GPU source missing or changed: {rel}. Use a clean pinned checkout.')
    # Readiness here means source presence only. The upstream engine setup
    # still needs to synchronize, compile, and be tested on a real device.
    print('Verified four original legacy GPU/memory patches and the patch series.', flush=True)


def brand(path, s):
    if path == ENV_REL:
        s=once(s, "    prefix = 'DM_TEX_BC_CPU=1\\n' if bc_on_cpu else ''",
               '    # NXFusion legacy memory preset; hardware BC detection remains upstream.\n'
               '    prefix = ' + repr(LEGACY_ENV) + " if bc_on_cpu else ''")
        ast.parse(s)
        return s
    if path == EN_REL:
        texts = {
            'opt.bc': ('Older devices (A15 / A16 and earlier)', 'Legacy GPU compatibility (A13–A16, experimental)'),
            'opt.bc.note': ('Decode BC textures on the CPU for GPUs without BC support: iPhone 13 and earlier, A16 iPads. Leave it off on newer devices, because the GPU path is faster.',
                            'Use the native automatic BC/ASTC fallback, compact HDR textures and lower texture detail to reduce memory pressure on older iPhones and iPads. Turn off for standard quality. Game support still needs device testing.'),
            'msg.bcOn': ('Older-device mode: BC textures will be decoded on the CPU',
                         'NXFusion legacy GPU preset: automatic BC/ASTC fallback, compact HDR and reduced NVN texture detail. Device gameplay not verified.'),
        }
        for key,(old,new) in texts.items():
            s=once(s,json.dumps(key)+': '+json.dumps(old),json.dumps(key)+': '+json.dumps(new,ensure_ascii=False))
        json.loads(s)
        return s
    return brand_nebula(path, s)


brand_legacy = brand


def brand(path, s):
    from orion_layout import transform
    return transform(path, brand_legacy(path, s))


DESKTOP_PATHS = ['frontend-qt/nspb_qt/__main__.py','frontend-qt/nspb_qt/ui.py','frontend-qt/nspb_qt/model.py','frontend-qt/nspb_qt/style.py']
PATHS = DESKTOP_PATHS + [ENV_REL, EN_REL]


def apply_branding(root):
    pending=[]
    for rel in PATHS:
        original=subprocess.check_output(['git','-C',str(root),'show','HEAD:'+rel]).decode('utf-8')
        changed=brand(rel,original)
        p=root/rel
        actual=p.read_text(encoding='utf-8')
        accepted = [original, changed, brand_legacy(rel, original)]
        if rel in DESKTOP_PATHS:
            if not rel.endswith('/style.py'):
                accepted.append(brand_old(rel, original))
            accepted.extend([brand_galaxy(rel, original), brand_nebula(rel, original)])
        if actual not in accepted:
            raise RuntimeError(f'{rel} has unrelated local changes; no branding changes written.')
        pending.append((p,changed))
    logo=(BASE/'nxfusion.png').read_bytes()
    if hashlib.sha1(b'blob '+str(len(logo)).encode()+b'\0'+logo).hexdigest() != '2132cf72ec7c282785f2d30882a24b9c40696a8b':
        raise RuntimeError('NXFusion original logo failed integrity check')
    if not (root/'LICENSE').is_file(): raise RuntimeError('Upstream license missing')
    assets=[]
    for src,name in [('nxfusion.png','app_icon.png'),('nxfusion.ico','app_icon.ico')]:
        rel='frontend-qt/nspb_qt/assets/'+name
        target=root/rel; data=(BASE/src).read_bytes()
        old=subprocess.run(['git','-C',str(root),'show','HEAD:'+rel],capture_output=True)
        if target.exists() and target.read_bytes()!=data and (old.returncode or target.read_bytes()!=old.stdout):
            raise RuntimeError(f'{rel} has unrelated changes; no files overwritten.')
        assets.append((target,data))
    for p,changed in pending:
        if p.read_text(encoding='utf-8')!=changed:
            with tempfile.NamedTemporaryFile('w',encoding='utf-8',newline='\n',dir=p.parent,delete=False) as f:
                f.write(changed); tmp=Path(f.name)
            try: os.replace(tmp,p)
            finally: tmp.unlink(missing_ok=True)
    for target,data in assets:
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    (root/'NXFUSION-ATTRIBUTION.md').write_text(
        '# NXFusion desktop edition\n\nBased on NX2Apple by LNPANDY and contributors, and nxnative by seedds and contributors.\n'
        f'\nUpstream source: {URL}\n\nPinned revision: {PIN}\n\n'
        'Desktop logo, Galaxy palette, Orion sidebar and separate build workspace, reusable stage rows, log batching, native Mac default, name, settings namespace and update policy changed. Original MIT LICENSE retained.\n'
        'Original upstream legacy GPU patches verified; the optional older-device toggle exports the NXFusion legacy memory preset. Game engine, shaders, driver, and library logic remain upstream. Internal iOS package names and protocols remain unchanged.\n',encoding='utf-8')


def gui_python():
    return VENV/('Scripts/python.exe' if os.name=='nt' else 'bin/python')


def prepare_gui():
    python=gui_python()
    if not python.is_file(): call([sys.executable,'-m','venv',VENV])
    probe=[str(python),'-c','from PySide6 import QtCore, QtGui, QtWidgets, QtSvg']
    if subprocess.run(probe,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        call([python,'-m','pip','install','--disable-pip-version-check','PySide6-Essentials'])
    call(probe)


def launch():
    env=dict(os.environ, NSPB_REPO=str(ROOT), NSPB_STATE_DIR=str(BASE/'state'), GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    call([gui_python(),'-m','nspb_qt'],cwd=ROOT/'frontend-qt',env=env)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true');p.add_argument('--launch',action='store_true');a=p.parse_args()
    if sys.version_info[:2] != (3,12): raise RuntimeError('Use Python 3.12 (py -3.12 on Windows, python3.12 on macOS).')
    if sys.platform == 'darwin':
        import platform
        if platform.machine() != 'arm64':
            raise RuntimeError('Native macOS building requires Apple Silicon and native ARM64 Python 3.12 (not Rosetta).')
    if a.launch:
        if not gui_python().is_file() or not (ROOT/'NXFUSION-ATTRIBUTION.md').is_file(): raise RuntimeError('Run Install NXFusion first.')
    else:
        checkout(ROOT);verify_legacy_sources(ROOT);apply_branding(ROOT);prepare_gui()
        print('NXFusion source prepared. Orion workspace and legacy preset prepared; upstream engine synchronization, compilation and gameplay are not yet verified.',flush=True)
    if not a.prepare_only: launch()

if __name__=='__main__':
    try: main()
    except (OSError, subprocess.CalledProcessError, ValueError, RuntimeError) as e:
        print('NXFusion setup failed:',e,file=sys.stderr);raise SystemExit(1)
