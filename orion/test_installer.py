import hashlib, tempfile, unittest, subprocess, ast, json, os
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from install_nxfusion import brand, brand_old, brand_galaxy, STAGE_METHOD, checkout, apply_branding, PATHS, GALAXY_PALETTE, BASE, LOG_METHODS, brand_nebula, brand_legacy, DESKTOP_PATHS, ENV_REL, EN_REL, LEGACY_ENV, verify_legacy_sources, git_blob
FIXTURES = {
PATHS[0]: "def main():\n    app.setApplicationDisplayName('NX2Apple')\n    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('nxnative.nx2apple.launcher')\n",
PATHS[1]: '''class UI:
    def init(self):
        self.setWindowTitle(f'NX2Apple v{APP_VERSION}')
        self.title_label = QLabel('NX2Apple')
        self.title_label.setStyleSheet('font-size: 16pt; font-weight: 800; color: #ffffff;')
        self.title_label.setMinimumWidth(0)
        root_col.setContentsMargins(0, 0, 0, 0)
        root_col.setSpacing(0)
        root_col.addWidget(self.top_bar)
        root_col.addWidget(self.engine_banner)
        root_col.addWidget(self.stale_shader_banner)
        root_col.addWidget(self.stack, 1)
        self.resize(1080, 800)
        self.setMinimumSize(820, 440)
        # Connect model signals (tracked so closeEvent breaks Python bound-method cycles cleanly)
        pairs = (('stagesChanged', self._refresh_stages),)
    def _build_builds_page(self) -> QWidget:
        old_page()
    def _make_input_slot_row(self, key: str, title_key: str, req: bool, multi: bool) -> QWidget:
        old_row()
    def _build_action_card(self) -> CardGroup:
        act = QHBoxLayout(r)
        act.addWidget(self.build_btn)
        act.addWidget(self.add_queue_btn)
        act.addWidget(self.footer, 1)
        act.addWidget(self.reveal_ipa_btn)
        act.addWidget(self.reveal_arc_btn)
        act.addWidget(self.reveal_app_btn)
        return grp
    def _build_files_card(self) -> CardGroup:
        self.input_rows: dict[str, dict] = {}
        return grp
    def _switch_page(self, page_id: str) -> None:
        self._current_page = page_id
    def _refresh_running(self) -> None:
        pass
    def _append_log(self, s: str) -> None:
        old_append(s)
    def _refresh_stages(self) -> None:
        while False:
            pass
    def _copy_log(self) -> None:
        pass
    def _export_log(self) -> None:
        pass
    def _copy_diagnostics(self) -> None:
        pass
    def _on_finished(self, ok: bool, note: str) -> None:
        pass
    def closeEvent(self, event) -> None:
        pass
''',
PATHS[2]: "class Model:\n    def init(self):\n        self.settings = QSettings('NS Port Builder', 'NSPortBuilder')\n        self.target = 'ios'   # 'ios' (an IPA) or 'mac-app' (a double-clickable Mac app; macOS only)\n    def check_app_update(self, silent=False):\n        \"\"\"Original\"\"\"\n        run_upstream_update()\n    def perform_app_update(self):\n        run_upstream_update()\n    def update_repo(self):\n        git_pull()\n    def build(self):\n        real_driver()\n",
PATHS[3]: '\n'.join(f"{k} = '#000000'" for k in GALAXY_PALETTE)+ '\nSTYLESHEET = f"""\nQFrame#topBar {{\n    background: {BG};\n}}\nQProgressBar::chunk {{\n    background: {ACCENT};\n}}\n"""\n'
}
FIXTURES[ENV_REL] = "def ios_env_file_text(lang: Lang, *, bc_on_cpu: bool = False) -> str:\n    prefix = 'DM_TEX_BC_CPU=1\\n' if bc_on_cpu else ''\n    return f'{prefix}{ios_game_menu_env_line(lang)}\\n{ios_screenshot_env_line(lang)}\\n'\n"
FIXTURES[EN_REL] = json.dumps({
    'opt.bc': 'Older devices (A15 / A16 and earlier)',
    'opt.bc.note': 'Decode BC textures on the CPU for GPUs without BC support: iPhone 13 and earlier, A16 iPads. Leave it off on newer devices, because the GPU path is faster.',
    'msg.bcOn': 'Older-device mode: BC textures will be decoded on the CPU',
    'other': 'Keep unchanged',
}, indent=2)

def git(path,*args):
    return subprocess.check_output(['git','-C',str(path),*args],stderr=subprocess.STDOUT).decode().strip()
class Tests(unittest.TestCase):
    def test_brand(self):
        self.assertIn("setApplicationDisplayName('NXFusion')",brand(PATHS[0],FIXTURES[PATHS[0]]))
        s=brand(PATHS[1],FIXTURES[PATHS[1]])
        self.assertIn("QLabel('NXFusion')",s);self.assertIn('Orion',s);self.assertIn('start(120)',s);self.assertIn('NXFUSION   /   BUILD STUDIO',s);self.assertIn('self.orion_sidebar',s)
        self.assertIn('self._galaxy_flush_log()',s);ast.parse(s)
        s=brand(PATHS[2],FIXTURES[PATHS[2]])
        self.assertIn('real_driver()',s);self.assertNotIn('run_upstream_update()',s);self.assertIn("self.target = 'mac-app' if pu.IS_MAC else 'ios'",s)
    def test_orion_navigation(self):
        from orion_layout import NAV_METHODS
        from pathlib import Path
        class MockWidget:
            def __init__(self): self.visible=True; self.checked=False; self.value=''
            def setVisible(self,value): self.visible=value
            def setChecked(self,value): self.checked=value
            def setValue(self,value): self.value=value
            def hide(self): self.visible=False
            def text(self): return self.value
            def setText(self,value): self.value=value
        ns={}
        exec('class UI:\n'+NAV_METHODS,ns)
        u=ns['UI'](); u._current_page='builds';u._orion_section='sources'
        u._orion_sections={k:(MockWidget(),None) for k in ('sources','options','activity')}
        u._orion_nav={('builds',k):MockWidget() for k in u._orion_sections}
        u._orion_nav[('library','')]=MockWidget()
        bar=MockWidget();u.scroll=SimpleNamespace(verticalScrollBar=lambda:bar)
        u.top_bar=SimpleNamespace(nav_container=MockWidget());u.settings_btn=MockWidget()
        u._switch_page=lambda page:setattr(u,'_current_page',page)
        u.m=SimpleNamespace(running=False,game_folder=None,base_path='/games/Test.nsp',target='ios')
        u.orion_context=MockWidget()
        u._orion_go('builds','options')
        self.assertTrue(u._orion_nav[('builds','options')].checked)
        self.assertFalse(u._orion_sections['sources'][0].visible)
        u._orion_update_status();self.assertIn('Test',u.orion_context.text())
        u.m.running=True;u._orion_update_status()
        self.assertTrue(u._orion_sections['activity'][0].visible)
        self.assertTrue(u._orion_nav[('builds','activity')].checked)
        u._orion_go('builds','sources');u._orion_update_status()
        self.assertEqual(u._orion_section,'sources')
        self.assertFalse(u.top_bar.nav_container.visible)
    def test_orion_actions_preserved(self):
        s=brand(PATHS[1],FIXTURES[PATHS[1]])
        tree=ast.parse(s)
        def method(name):return ast.get_source_segment(s,next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name))
        for name in ['_build_files_card','_build_target_card','_build_install_card','_build_engine_switcher_card','_build_action_card','_build_stages_card','_build_log_card','_build_failure_card','BuildQueueCard']:
            self.assertIn(name,method('_build_builds_page'))
        for name in ['_pick_input','_clear_input']:
            self.assertIn(name,method('_make_input_slot_row'))
        self.assertIn('act.addWidget(self.footer)',method('_build_action_card'))
        self.assertIn('self._orion_update_status()',method('_refresh_running'))
        self.assertIn('self._orion_select(\'activity\')',method('_on_finished'))
    def test_palette(self):
        s=brand(PATHS[3],FIXTURES[PATHS[3]])
        self.assertIn("ACCENT = '#b5a1ff'",s);self.assertIn('qlineargradient',s)
    def test_missing_anchor(self):
        with self.assertRaises(ValueError):brand(PATHS[0],'pass\n')
    def test_logo(self):
        b=(BASE/'nxfusion.png').read_bytes();self.assertEqual(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'2132cf72ec7c282785f2d30882a24b9c40696a8b');self.assertEqual((BASE/'nxfusion.ico').read_bytes()[:4],b'\0\0\1\0')
    def test_fetch_upgrade_reapply(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'upstream';src.mkdir();git(src,'init');git(src,'config','core.autocrlf','false')
            for rel,content in FIXTURES.items():
                p=src/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content, encoding='utf-8', newline='\n')
            (src/'LICENSE').write_text('MIT license fixture\n', encoding='utf-8', newline='\n');(src/'driver.py').write_text('unchanged\n', encoding='utf-8', newline='\n')
            git(src,'add','.');git(src,'-c','user.email=test@example.test','-c','user.name=Test','commit','-m','fixture')
            pin=git(src,'rev-parse','HEAD');target=root/'dest';checkout(target,src.as_uri(),pin)
            for rel in PATHS[:3]:(target/rel).write_text(brand_old(rel,FIXTURES[rel]), encoding='utf-8', newline='\n')
            apply_branding(target)
            for rel in DESKTOP_PATHS: (target/rel).write_text(brand_galaxy(rel,FIXTURES[rel]), encoding='utf-8', newline='\n')
            for rel in [ENV_REL, EN_REL]: (target/rel).write_text(FIXTURES[rel], encoding='utf-8', newline='\n')
            apply_branding(target)
            for rel in DESKTOP_PATHS: (target/rel).write_text(brand_nebula(rel,FIXTURES[rel]), encoding='utf-8', newline='\n')
            for rel in [ENV_REL, EN_REL]: (target/rel).write_text(FIXTURES[rel], encoding='utf-8', newline='\n')
            apply_branding(target);apply_branding(target)
            for rel in PATHS: (target/rel).write_text(brand_legacy(rel,FIXTURES[rel]), encoding='utf-8', newline='\n')
            apply_branding(target)
            self.assertIn('Orion',(target/PATHS[1]).read_text(encoding='utf-8'));self.assertEqual((target/'driver.py').read_text(encoding='utf-8'),'unchanged\n')
            self.assertEqual((target/'frontend-qt/nspb_qt/assets/app_icon.png').read_bytes(),(BASE/'nxfusion.png').read_bytes())
            (target/PATHS[1]).write_text('# custom edit\n', encoding='utf-8', newline='\n')
            with self.assertRaises(RuntimeError):apply_branding(target)
            self.assertEqual((target/PATHS[1]).read_text(encoding='utf-8'),'# custom edit\n');self.assertEqual((target/'LICENSE').read_text(encoding='utf-8'),'MIT license fixture\n')
    def test_batch_no_loss(self):
        ns={'stale_reason':lambda s:None};exec('class UI:\n'+LOG_METHODS,ns);u=ns['UI']()
        class Timer:
            def __init__(self):self.active=False;self.calls=0
            def isActive(self):return self.active
            def start(self,n):self.active=True;self.calls+=1
            def stop(self):self.active=False
        class Cursor:
            MoveOperation=SimpleNamespace(End=1)
            def __init__(self):self.chunks=[]
            def movePosition(self,*_):pass
            def insertText(self,s):self.chunks.append(s)
        c=Cursor();bar=SimpleNamespace(maximum=lambda:0,value=lambda:0,setValue=lambda v:None)
        u.log=SimpleNamespace(textCursor=lambda:c,verticalScrollBar=lambda:bar,setTextCursor=lambda c:None,ensureCursorVisible=lambda:None)
        u._galaxy_pending_log=[];u._galaxy_log_timer=Timer();u._galaxy_stage_timer=Timer()
        for i in range(1000):u._append_log(str(i)+'\n');u._galaxy_schedule_stages()
        self.assertEqual(u._galaxy_log_timer.calls,1);self.assertEqual(u._galaxy_stage_timer.calls,1)
        u._galaxy_flush_log();self.assertEqual(c.chunks,[''.join(str(i)+'\n' for i in range(1000))]);self.assertEqual(u._galaxy_pending_log,[])
    def test_stage_row_reuse(self):
        class Widget:
            allocations=0
            def __init__(self,text='',**kwargs):
                Widget.allocations += 1; self.value=text; self.style=''; self.deleted=False
            def setObjectName(self,*_):pass
            def setSizePolicy(self,*_):pass
            def setStyleSheet(self,s):self.style=s
            def text(self):return self.value
            def setText(self,v):self.value=v
            def hide(self):pass
            def deleteLater(self):self.deleted=True
        class Layout:
            def __init__(self,*_):self.widgets=[]
            def setContentsMargins(self,*_):pass
            def setSpacing(self,*_):pass
            def addWidget(self,w,*_):self.widgets.append(w)
            def count(self):return len(self.widgets)
            def takeAt(self,i):
                w=self.widgets.pop(i);return SimpleNamespace(widget=lambda:w)
        colors=SimpleNamespace(NEUTRAL_DOT='gray',GREEN='green',AMBER='yellow',RED='red',MUTED='muted')
        ns=dict(QWidget=Widget,QHBoxLayout=Layout,QLabel=Widget,ElidedLabel=Widget,_dot=lambda c:Widget(),style=colors,QSizePolicy=SimpleNamespace(Maximum=1,Preferred=2),Qt=SimpleNamespace(ElideMiddle=1,AlignRight=2,AlignVCenter=4))
        exec('class UI:\n    def _refresh_stages(self):\n'+STAGE_METHOD,ns)
        u=ns['UI']();u.stages_col=Layout();u._refresh_progress_visibility=lambda:None;u._refresh_activity_bar=lambda:None
        st=SimpleNamespace(name='Metal shaders',state='running',detail='0%');u.m=SimpleNamespace(stages=[st]);u._refresh_stages()
        count=Widget.allocations;original=u.stages_col.widgets[0]; detail=u._nebula_stage_rows[0][2]
        for i in range(1,101):st.detail=str(i)+'%';u._refresh_stages()
        self.assertEqual(Widget.allocations,count);self.assertEqual(detail.text(),'100%');self.assertIs(u.stages_col.widgets[0],original)
        st.state='failed';u._refresh_stages();self.assertEqual(detail.text(),'');self.assertIn('red',u._nebula_stage_rows[0][0].style)
        u.m.stages.append(SimpleNamespace(name='Pack IPA',state='running',detail='1/2'));u._refresh_stages();self.assertTrue(original.deleted);self.assertEqual(u.stages_col.count(),2)
        u.m.stages=[];u._refresh_stages();self.assertEqual(u.stages_col.count(),0)
    def test_mac_commands(self):
        for name in ['Install NXFusion.command','Launch NXFusion.command']:
            p = BASE / name
            self.assertTrue(p.is_file())
            script = p.read_text(encoding='utf-8')
            self.assertTrue(script.startswith('#!/bin/bash\n'))
            self.assertIn('python3.12 install_nxfusion.py', script)
            # Windows can resolve bash.exe to WSL, even with no Linux distribution.
            # Real bash syntax validation is performed on the Linux and macOS CI jobs.
            if os.name != 'nt':
                subprocess.run(['bash', '-n'], input=script, encoding='utf-8', check=True)
        self.assertIn('arm64',(BASE/'Install NXFusion.command').read_text(encoding='utf-8'))
    def test_legacy_env_is_opt_in(self):
        ns={'Lang': str, 'ios_game_menu_env_line':lambda lang:'DM_GAME_MENU_TEXT=menu',
            'ios_screenshot_env_line':lambda lang:'DM_SCREENSHOT_TEXT=shot'}
        exec(brand(ENV_REL,FIXTURES[ENV_REL]), ns)
        f=ns['ios_env_file_text']; standard='DM_GAME_MENU_TEXT=menu\nDM_SCREENSHOT_TEXT=shot\n'
        self.assertEqual(f('en'),standard)
        self.assertEqual(f('en',bc_on_cpu=True),LEGACY_ENV+standard)
        self.assertNotIn('DM_TEST_NO_BC',LEGACY_ENV)
        self.assertEqual(len(LEGACY_ENV.strip().splitlines()),4)
    def test_legacy_label(self):
        result=json.loads(brand(EN_REL,FIXTURES[EN_REL]))
        self.assertIn('A13–A16',result['opt.bc']); self.assertIn('experimental',result['opt.bc'])
        self.assertEqual(result['other'],'Keep unchanged')
    def test_patch_integrity_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); data=b'original patch'; f=root/'patches'/'file.patch'; f.parent.mkdir();f.write_bytes(data)
            with patch('install_nxfusion.ENGINE_PATCHES',{'patches/file.patch':git_blob(data)}):
                verify_legacy_sources(root)
                f.write_bytes(b'changed')
                with self.assertRaisesRegex(RuntimeError,'missing or changed'):verify_legacy_sources(root)
                f.unlink()
                with self.assertRaises(RuntimeError):verify_legacy_sources(root)
if __name__=='__main__':unittest.main()
