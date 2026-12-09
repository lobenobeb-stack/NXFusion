"""Opt-in network configuration for Orion. No new network transport or authentication."""
import ast

MODES = ('off', 'lan', 'online')
UI_ANCHOR = '        grp.add_row(r_bc)\n        grp.add_divider()'
UI_ADD = '''
        # NXFusion network mode: session-only; offline on every launch.
        from PySide6.QtWidgets import QComboBox
        network_row = QWidget()
        network_layout = QHBoxLayout(network_row)
        network_layout.setContentsMargins(18, 12, 18, 12)
        network_label = QLabel('Network mode (iOS builds, experimental)')
        network_label.setWordWrap(True)
        network_layout.addWidget(network_label, 1)
        self.nxfusion_network_choice = QComboBox()
        self.nxfusion_network_choice.addItem('Offline (default)', 'off')
        self.nxfusion_network_choice.addItem('Local multiplayer (LAN)', 'lan')
        self.nxfusion_network_choice.addItem('Internet transport (experimental)', 'online')
        self.m.nxfusion_network_mode = 'off'
        self.nxfusion_network_choice.currentIndexChanged.connect(
            lambda _: setattr(self.m, 'nxfusion_network_mode', self.nxfusion_network_choice.currentData()))
        self.nxfusion_network_choice.setToolTip('Use only with supported games and authorized services. No Nintendo account or matchmaking support is added. Setting applies at build time, including queued builds.')
        network_layout.addWidget(self.nxfusion_network_choice)
        grp.add_row(network_row)
        grp.add_divider()
'''
MODEL_OLD = 'ios_env_file_text(self.lang, bc_on_cpu=self.bc_on_cpu),'
MODEL_NEW = '''(ios_env_file_text(self.lang, bc_on_cpu=self.bc_on_cpu)
                             + '\\nDM_NETWORK=' + (getattr(self, 'nxfusion_network_mode', 'off')
                                 if getattr(self, 'nxfusion_network_mode', 'off') in ('off', 'lan', 'online') else 'off') + '\\n'),'''
BRAND_ANCHOR = "DESKTOP_PATHS = ['frontend-qt/nspb_qt/__main__.py'"
ACCEPT_OLD = '        accepted = [original, changed, brand_legacy(rel, original), brand_orion_base(rel, original)]'
ACCEPT_NEW = ACCEPT_OLD[:-1] + ', brand_compat_base(rel, original)]'
BRAND_ADD = '''# NXFusion network integration; retain preceding branding for upgrades.
brand_compat_base = brand


def brand(path, s):
    s = brand_compat_base(path, s)
    if path.endswith('/ui.py'):
        anchor = ''' + repr(UI_ANCHOR) + '''
        if s.count(anchor) != 1:
            raise ValueError('Unexpected Orion network UI anchor')
        s = s.replace(anchor, anchor + ''' + repr(UI_ADD) + ''', 1)
    elif path.endswith('/model.py'):
        anchor = ''' + repr(MODEL_OLD) + '''
        if s.count(anchor) != 2:
            raise ValueError('Unexpected Orion network model anchors')
        s = s.replace(anchor, ''' + repr(MODEL_NEW) + ''')
    if path.endswith(('/ui.py','/model.py')):
        ast.parse(s)
    return s


'''


def exact(s, old, new):
    if s.count(new) == 1: return s
    if s.count(old) != 1: raise ValueError('Unexpected network source anchor: '+old[:70])
    return s.replace(old,new,1)


def installer(s):
    s=exact(s,BRAND_ANCHOR,BRAND_ADD+BRAND_ANCHOR)
    s=exact(s,ACCEPT_OLD,ACCEPT_NEW)
    ast.parse(s)
    return s


def fixture(s):
    old='    def _build_builds_page(self) -> QWidget:\n'
    new='    def _build_target_card(self):\n'+UI_ANCHOR+'\n'+old
    s=exact(s,old,new)
    old='        real_driver()\\n'
    new=('        env_a = (ios_env_file_text(self.lang, bc_on_cpu=self.bc_on_cpu),)\\n'
         '        env_b = (ios_env_file_text(self.lang, bc_on_cpu=self.bc_on_cpu),)\\n'+old)
    s=exact(s,old,new)
    ast.parse(s)
    return s

CI_OLD = '''    if platform=='ios' and chip in LEGACY:
        preset=root/'legacy.env';preset.write_text(orion.LEGACY_ENV,encoding='utf-8')
        args+=['--env-file',str(preset)]'''
CI_NEW = '''    network = os.environ.get('NETWORK_MODE', 'off')
    if network not in ('off', 'lan', 'online'):
        raise ValueError('Invalid network mode')
    if platform == 'ios' and (chip in LEGACY or network != 'off'):
        preset=root/('legacy.env' if chip in LEGACY else 'network.env')
        text=orion.LEGACY_ENV if chip in LEGACY else ''
        preset.write_text(text + 'DM_NETWORK=' + network + '\\n', encoding='utf-8')
        args+=['--env-file',str(preset)]'''


def ci(s):
    s=exact(s,CI_OLD,CI_NEW)
    old='    config(os.environ);root.mkdir(parents=True,exist_ok=True)'
    new="    if os.environ.get('NETWORK_MODE', 'off') not in ('off', 'lan', 'online'): raise ValueError('Invalid network mode')\n"+old
    s=exact(s,old,new)
    old="'artifact':final.name,'device_gameplay_verified':False"
    new="'artifact':final.name,'network_mode_requested':os.environ.get('NETWORK_MODE','off') if platform=='ios' else 'not configured','device_gameplay_verified':False"
    s=exact(s,old,new)
    ast.parse(s)
    return s


def workflow(s):
    old='      preflight_only:\n'
    new='''      network_mode:
        description: Experimental iOS network transport (no account or matchmaking support)
        type: choice
        options: ["off", "lan", "online"]
        default: "off"
'''+old
    s=exact(s,old,new)
    old='      GAME_FORMAT: ${{ inputs.game_format }}'
    return exact(s,old,old+'\n      NETWORK_MODE: ${{ inputs.network_mode }}')
