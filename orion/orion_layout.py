"""NXFusion's original workspace layout overlay. Only desktop presentation is changed."""
from __future__ import annotations
import ast

# Code is injected into the pinned UI class, retaining every original signal and
# handler used by the native builder. No engine, file parser, or compiler replacement.
SHELL = '''        # ORION: independent left navigation, with a single scrollable content area.
        self.top_bar.nav_container.hide()
        self.settings_btn.hide()
        workspace = QWidget()
        shell = QHBoxLayout(workspace)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(12)
        self.orion_sidebar = QFrame()
        self.orion_sidebar.setObjectName('orionRail')
        self.orion_sidebar.setFixedWidth(168)
        rail = QVBoxLayout(self.orion_sidebar)
        rail.setContentsMargins(12, 16, 12, 14)
        rail.setSpacing(7)
        kicker = QLabel('WORKSPACE')
        kicker.setObjectName('orionEyebrow')
        rail.addWidget(kicker)
        self._orion_nav = {}
        for page, section, label in (
            ('library', '', 'Game library'),
            ('builds', 'sources', '01   Import games'),
            ('builds', 'options', '02   Build options'),
            ('builds', 'activity', '03   Build activity'),
            ('settings', '', 'Settings & tools'),
        ):
            button = QPushButton(label)
            button.setObjectName('orionNav')
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, p=page, s=section: self._orion_go(p, s))
            self._orion_nav[(page, section)] = button
            rail.addWidget(button)
        rail.addStretch(1)
        target_label = QLabel('MAC + iOS' if pu.IS_MAC else 'iOS BUILDER')
        target_label.setObjectName('orionEyebrow')
        rail.addWidget(target_label)
        version = QLabel('NXFusion 0.37.3 Beta')
        version.setObjectName('orionCaption')
        rail.addWidget(version)
        credits = QLabel('Powered by NX2Apple / nxnative')
        credits.setObjectName('orionCaption')
        credits.setWordWrap(True)
        rail.addWidget(credits)
        shell.addWidget(self.orion_sidebar)
        content = QWidget()
        content_col = QVBoxLayout(content)
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(8)
        shell.addWidget(content, 1)
        root_col.addWidget(workspace, 1)
'''

BUILD_BODY = '''        body = QWidget()
        self.body_col = QVBoxLayout(body)
        self.body_col.setContentsMargins(16, 16, 16, 24)
        self.body_col.setSpacing(14)
        # Keep the original heading object because the model updates its text.
        # Place it within a distinct workspace header.
        masthead = QFrame()
        masthead.setObjectName('orionMasthead')
        mast = QVBoxLayout(masthead)
        mast.setContentsMargins(18, 14, 18, 14)
        mast.setSpacing(6)
        tag = QLabel('NXFUSION   /   BUILD STUDIO')
        tag.setObjectName('orionEyebrow')
        mast.addWidget(tag)
        self.build_heading = CardPageHeading('Build studio', self.m.t('build.intro'))
        mast.addWidget(self.build_heading)
        self.orion_context = QLabel('')
        self.orion_context.setObjectName('orionCaption')
        self.orion_context.setWordWrap(True)
        mast.addWidget(self.orion_context)
        self.body_col.addWidget(masthead)
        # Start/cancel, queue, output location and disk-space blocker stay visible
        # in every build view. Existing callbacks preserve build safety checks.
        self.action_group = self._build_action_card()
        self.body_col.addWidget(self.action_group)
        self.running_setup = QToolButton()
        self.running_setup.setCheckable(True)
        self.running_setup.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.running_setup.toggled.connect(self._refresh_build_inputs)
        self.body_col.addWidget(self.running_setup, 0, Qt.AlignLeft)
        self._orion_sections = {}
        self._orion_section = 'sources'
        for key, title, note in (
            ('sources', '01  /  Import', 'Add your own game, update and output location.'),
            ('options', '02  /  Configure', 'Choose the engine, target and export format.'),
            ('activity', '03  /  Monitor', 'Follow the build queue, compiler stages and log.'),
        ):
            panel = QWidget()
            col = QVBoxLayout(panel)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(12)
            heading = QLabel(title)
            heading.setObjectName('orionSectionTitle')
            hint = QLabel(note)
            hint.setObjectName('orionCaption')
            hint.setWordWrap(True)
            col.addWidget(heading)
            col.addWidget(hint)
            self._orion_sections[key] = (panel, col)
            self.body_col.addWidget(panel)
            panel.setVisible(key == 'sources')
        sources = self._orion_sections['sources'][1]
        options = self._orion_sections['options'][1]
        activity = self._orion_sections['activity'][1]
        self.setup_hint_card = self._build_setup_hint_card()
        sources.addWidget(self.setup_hint_card)
        self.files_group = self._build_files_card()
        sources.addWidget(self.files_group)
        forward = QPushButton('Continue to build options  →')
        forward.setObjectName('primary')
        forward.clicked.connect(lambda: self._orion_go('builds', 'options'))
        sources.addWidget(forward, 0, Qt.AlignRight)
        self.engine_group = self._build_engine_switcher_card()
        options.addWidget(self.engine_group)
        self.target_group = self._build_target_card()
        options.addWidget(self.target_group)
        self.install_group = self._build_install_card()
        options.addWidget(self.install_group)
        monitor = QPushButton('Open build monitor  →')
        monitor.clicked.connect(lambda: self._orion_go('builds', 'activity'))
        options.addWidget(monitor, 0, Qt.AlignRight)
        self.failure_box = self._build_failure_card()
        activity.addWidget(self.failure_box)
        self.stages_card = self._build_stages_card()
        activity.addWidget(self.stages_card)
        self.queue_card = bq.BuildQueueCard(self.m, self.m.build_queue)
        self.queue_card.selectGamesRequested.connect(self._open_queue_select_dialog)
        activity.addWidget(self.queue_card)
        self.log_group = self._build_log_card()
        activity.addWidget(self.log_group)
        self.body_col.addStretch(1)
        return body'''

# Keep the original dictionary contract so _refresh_inputs and _pick_input work.
INPUT_BODY = '''        w = QFrame()
        w.setObjectName('orionTile')
        col = QVBoxLayout(w)
        col.setContentsMargins(14, 12, 14, 12)
        col.setSpacing(7)
        header = QHBoxLayout()
        dot = _dot(style.NEUTRAL_DOT)
        header.addWidget(dot)
        title = QLabel(self.m.t(title_key))
        title.setObjectName('rowTitle')
        header.addWidget(title, 1)
        badge = QLabel('WHEN NEEDED' if key == 'keys' else 'REQUIRED' if req else 'OPTIONAL')
        badge.setObjectName('orionEyebrow')
        header.addWidget(badge)
        col.addLayout(header)
        path = QLabel()
        path.setObjectName('mono')
        path.setWordWrap(True)
        path.setMinimumWidth(0)
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(path)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        clear = QPushButton(self.m.t('data.clear'))
        clear.setObjectName('ghost')
        clear.clicked.connect(lambda _=False, k=key: self._clear_input(k))
        buttons.addWidget(clear)
        choose = QPushButton(self.m.t('data.choose'))
        choose.setMinimumWidth(112)
        choose.clicked.connect(lambda _=False, k=key, m=multi: self._pick_input(k, m))
        buttons.addWidget(choose)
        col.addLayout(buttons)
        self.input_rows[key] = dict(dot=dot, title=title, title_key=title_key,
                                    path=path, clear=clear, choose=choose, req=req)
        return w'''

NAV_METHODS = '''    def _orion_go(self, page, section=''):
        self._switch_page(page)
        if page == 'builds' and section:
            self._orion_select(section)

    def _orion_select(self, section):
        if section not in self._orion_sections:
            return
        self._orion_section = section
        for key, (panel, _layout) in self._orion_sections.items():
            panel.setVisible(key == section)
        self.scroll.verticalScrollBar().setValue(0)
        self._orion_sync_nav()

    def _orion_sync_nav(self):
        selected = (self._current_page, self._orion_section if self._current_page == 'builds' else '')
        for key, button in self._orion_nav.items():
            button.setChecked(key == selected)
        self.top_bar.nav_container.hide()
        self.settings_btn.hide()

    def _orion_update_status(self):
        running = bool(self.m.running)
        was_running = getattr(self, '_orion_was_running', False)
        self._orion_was_running = running
        if running and not was_running and self._current_page == 'builds':
            self._orion_select('activity')
        from pathlib import Path
        name = (getattr(self.m.game_folder, 'name', '') if self.m.game_folder else '') or (Path(self.m.base_path).stem if self.m.base_path else 'No game selected')
        platform = 'macOS application' if self.m.target == 'mac-app' else 'iPhone / iPad IPA'
        text = f'{name}  •  {platform}'
        if self.orion_context.text() != text:
            self.orion_context.setText(text)
'''

STYLE = '''QFrame#orionRail {{
    background: #111629; border: 1px solid #303958; border-radius: 14px;
}}
QFrame#orionMasthead {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2a2050,stop:0.62 #1c2b4d,stop:1 #101a32);
    border: 1px solid #464269; border-radius: 16px;
}}
QFrame#orionTile {{
    background: #131a31; border: 1px solid #394366; border-radius: 10px;
    margin: 4px 10px;
}}
QLabel#orionEyebrow {{ color: #91cfff; font-weight: 700; font-size: 8pt; }}
QLabel#orionCaption {{ color: #a8b7dc; font-size: 9pt; }}
QLabel#orionSectionTitle {{ color: #ded4ff; font-size: 15pt; font-weight: 800; }}
QPushButton#orionNav {{ text-align: left; padding: 10px 9px; min-height: 24px;
    color: #b4bfdc; border: 1px solid transparent; border-radius: 8px; background: transparent; }}
QPushButton#orionNav:hover {{ background: #212b48; color: #f2f3ff; }}
QPushButton#orionNav:checked {{ background: #352b60; color: #e5dcff;
    border: 1px solid #7e6cd2; border-left: 3px solid #a99aff; font-weight: 700; }}
'''

def edit_method(s, name, transform):
    nodes = [n for n in ast.walk(ast.parse(s)) if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(nodes) != 1:
        raise ValueError('Expected one upstream method: '+name)
    n = nodes[0]
    lines = s.splitlines(keepends=True)
    old = ''.join(lines[n.lineno-1:n.end_lineno])
    new = transform(old)
    return ''.join(lines[:n.lineno-1])+new+''.join(lines[n.end_lineno:])

def replace_body(s, name, body):
    def update(old):
        i = old.index('\n')
        return old[:i+1]+body+'\n'
    return edit_method(s,name,update)

def exact(s,old,new):
    if s.count(old)!=1: raise ValueError('Orion anchor missing/ambiguous: '+old[:100])
    return s.replace(old,new,1)

def transform(rel,s):
    if rel.endswith('/style.py'):
        return exact(s, 'QFrame#topBar {{', STYLE+'\nQFrame#topBar {{')
    if not rel.endswith('/ui.py'): return s
    # Remove Nebula banner instead of stacking yet another banner on top.
    begin=s.index('        self.nebula_band = QFrame()')
    end=s.index('        root_col.addWidget(self.nebula_band)\n',begin)+len('        root_col.addWidget(self.nebula_band)\n')
    s=s[:begin]+SHELL+s[end:]
    s=exact(s,'        root_col.addWidget(self.engine_banner)','        content_col.addWidget(self.engine_banner)')
    s=exact(s,'        root_col.addWidget(self.stale_shader_banner)','        content_col.addWidget(self.stale_shader_banner)')
    s=exact(s,'        root_col.addWidget(self.stack, 1)','        content_col.addWidget(self.stack, 1)')
    s=exact(s,'NXFusion v0.37.3 Beta · Nebula','NXFusion v0.37.3 Beta · Orion')
    s=exact(s,'self.resize(1080, 800)','self.resize(1180, 800)')
    s=exact(s,'self.setMinimumSize(820, 440)','self.setMinimumSize(900, 460)')
    s=replace_body(s,'_build_builds_page',BUILD_BODY)
    s=replace_body(s,'_make_input_slot_row',INPUT_BODY)
    # Organize the old action controls into two rows to fit the narrower pane.
    def action(old):
        old=exact(old,'        act = QHBoxLayout(r)','        act = QVBoxLayout(r)\n        command = QHBoxLayout()\n        act.addLayout(command)')
        for w in ('self.build_btn','self.add_queue_btn'):
            old=exact(old,f'        act.addWidget({w})',f'        command.addWidget({w})')
        old=exact(old,'        act.addWidget(self.footer, 1)','        command.addStretch(1)\n        act.addWidget(self.footer)\n        outputs = QHBoxLayout()\n        act.addLayout(outputs)')
        for w in ('self.reveal_ipa_btn','self.reveal_arc_btn','self.reveal_app_btn'):
            old=exact(old,f'        act.addWidget({w})',f'        outputs.addWidget({w})')
        return old
    s=edit_method(s,'_build_action_card',action)
    def files(old):
        # Existing required input rows become discrete tiles; two optional cards
        # retain disclosure and all file handlers. Avoid forcing a narrow grid.
        old=exact(old,'        self.input_rows: dict[str, dict] = {}','        self.input_rows: dict[str, dict] = {}')
        return old
    s=edit_method(s,'_build_files_card',files)
    def page(old):
        old=exact(old, '        self._current_page = page_id', '        previous_page = self._current_page\n        self._current_page = page_id')
        return old+"        self._orion_sync_nav()\n        if page_id == 'builds':\n            if self.m.running or self._failed:\n                self._orion_select('activity')\n            elif previous_page != 'builds':\n                self._orion_select('sources')\n"
    s=edit_method(s,'_switch_page',page)
    # Keep the original engine and file visibility behavior, but switch the
    # workspace on actual running state transitions (not synthetic percentages).
    s=edit_method(s,'_refresh_running',lambda old: old+'        self._orion_update_status()\n')
    s=edit_method(s,'_on_finished',lambda old: old+"        if self._current_page == 'builds':\n            self._orion_select('activity')\n")
    # Error branches can activate layouts before the original handler returns;
    # select the monitor immediately on entry too so failure/log is visible.
    s=exact(s,'    def _on_finished(self, ok: bool, note: str) -> None:\n',
        '    def _on_finished(self, ok: bool, note: str) -> None:\n        if not ok:\n            self._orion_select(\'activity\')\n')
    pos=s.index('    def _switch_page(')
    s=s[:pos]+NAV_METHODS+'\n'+s[pos:]
    # Original top-bar controls still exist; the sidebar is the visible nav.
    # Hide the settings gear again after the upstream refresh.
    ast.parse(s)
    return s
