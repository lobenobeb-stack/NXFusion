"""Create a branded, isolated iBuilder source checkout. No game inputs."""
import argparse, hashlib, json, plistlib, re, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE/'pins.json').read_text())
REPO = 'https://github.com/Absenti/iBuilder.git'
BASE = PINS['ibuilder']
OLD = 'dev.ibuilder.app'
NEW = PINS['mobile_bundle_id']
EXACT = {
    'ios-app/HyperCore/App/Theme.swift':'50226b2d4bc323cc21fddd9922afd18d54007407',
    'ios-app/HyperCore/Pad/PadShell.swift':'67007f1a9565af57c154161c37314fa96cf5e2ae',
    'ios-app/HyperCore/Library/LibraryView.swift':'8ab5bb10418aa228588b28fca6484aa0c6dea91a',
    'ios-app/HyperCore/Assets.xcassets/AppIcon.appiconset/AppIcon.png':'13001529001e8ef6075b1ef4cffcbf4747e6bb91',
    'ios-app/project.yml':'7b44cff4b5929b1991a55a89d7f58d8096173a75',
    'ios-app/HyperCore/Support/Info.plist':'9f551bbffc2402ad14ded34b12f4c35918539f7a',
    'scripts/verify-ipa.sh':'19d00ac0ce0b481b17429fbe8016a29faf445e88',
    'ios-app/HyperCore/Settings/SettingsHome.swift':'7ab657ab0a4063b97eb9808f0ca0e9881e06987c',
    'ios-app/HyperCore/Library/GameSettingsCard.swift':'907410bf7d5b3bffa285b347afdf81aafe13b336',
    'crates/ibuilder-pipeline/src/settings.rs':'5dbb2cb6bd14fbd19e1693e952e3bad1f83cb0df',
    'ios-app/HyperCore/Library/TouchLayoutEditor.swift':'e60f1abc46c0b73929834faeeee05f40dd01aea6',
    'ios-app/HyperCore/Library/TouchLayoutLogic.swift':'dad2fa718d3ed5dc53fcd8963fbe56aed93c81de',
}

def network_settings(swift, rust):
    """Expose only the three modes implemented by the pinned host. Keep off as default."""
    swift=once(swift, '"lan_play": ["0", "1"]', '"lan_play": ["0", "1", "internet"]')
    start=swift.index('                        row("Multijoueur local",')
    end=swift.index('                    }\n', start)
    swift=once(swift, swift[start:end], '''                        row("Game network", caption: "LAN finds nearby players. Internet allows the game to contact external servers. Only enable it for trusted games. Account services and matchmaking are not provided.",
                            key: "lan_play", fallback: "0",
                            [("0", "Off"), ("1", "LAN"), ("internet", "Internet")])
''')
    for anchor, extra in [
        ('("lan_play", "1") => hit("DM_NETWORK", "lan"),', '("lan_play", "internet") => hit("DM_NETWORK", "online"),'),
        ('Some("lan") => rows.push(("lan_play", "1".into())),', 'Some("online") => rows.push(("lan_play", "internet".into())),'),
        ('assert_eq!(game_setting("lan_play", "online"), None);', 'assert_eq!(game_setting("lan_play", "internet"), Some(("DM_NETWORK", "online".into())));')
    ]:
        rust=once(rust, anchor, anchor+'\n        '+extra)
    rust=once(rust,'("lan_play", &["1", "0"])','("lan_play", &["1", "0", "internet"])')
    return swift.encode(),rust.encode()

def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])

def blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def once(s,old,new):
    if s.count(old)!=1: raise ValueError('Unexpected source anchor: '+old)
    return s.replace(old,new,1)

def config_values(text):
    return dict(line.split('=',1) for line in text.splitlines() if line and not line.startswith('#') and '=' in line)

def check_pins(root):
    chain=[s.strip() for s in (root/'scripts/rust-shader-chain.txt').read_text().splitlines() if s.strip() and not s.startswith('#')]
    if chain!=[PINS['mobile_chain']]: raise ValueError('Rust shader chain mismatch')
    v=config_values((root/'sidestore/engine-inputs.env').read_text())
    if v.get('ENGINE_INPUTS_SHA256')!=PINS['engine_archive_sha256']:raise ValueError('Engine archive pin mismatch')

APP='ios-app/HyperCore/'
NETWORK={
    'en':'NXFusion uses the local network for multiplayer, Studio pairing and build requests, and game servers you choose.',
    'es':'NXFusion usa la red local para el multijugador, la vinculación y las solicitudes de compilación en Studio y los servidores de juegos que elijas.',
    'fr':'NXFusion utilise le réseau local pour le multijoueur, le jumelage et les demandes de compilation avec Studio et les serveurs de jeux choisis.',
    'zh-Hans':'NXFusion 使用本地网络进行多人游戏、与 Studio 配对并请求构建，以及连接你选择的游戏服务器。',
}


def replace_network_notice(data,locale):
    key=b'"NSLocalNetworkUsageDescription"'
    line=key+b' = "'+NETWORK[locale].encode()+b'";'
    result,n=re.subn(key+rb'\s*=\s*"[^"]*";',line,data)
    if n!=1:raise ValueError('Missing or duplicate network notice for '+locale)
    return result


def section(source,begin,end,replacement):
    if source.count(begin)!=1:raise ValueError('Missing or ambiguous section '+begin)
    start=source.index(begin)
    return source[:start]+replacement+source[source.index(end,start+len(begin)):]


def identity(root,updates,get,verify):
    assets=APP+'Assets.xcassets/'
    def add(name,data):
        if (root/name).exists():raise ValueError('Unexpected upstream identity file '+name)
        updates[name]=data

    def catalog(folder,**contents):
        contents['info']={'author':'xcode','version':1}
        add(assets+folder+'/Contents.json',json.dumps(contents,indent=2).encode())

    updates[assets+'AppIcon.appiconset/AppIcon.png']=(HERE/'NXFusion.png').read_bytes()
    add(APP+'App/NXFusionIdentity.swift',(HERE/'NXFusionIdentity.swift').read_bytes())
    add(assets+'FusionMark.imageset/Mark.png',(HERE/'NXFusionMark.png').read_bytes())
    catalog('FusionMark.imageset',images=[{'idiom':'universal','scale':'3x','filename':'Mark.png'}])
    catalog('FusionGround.colorset',colors=[{'idiom':'universal','color':{
        'color-space':'srgb','components':{'red':'0x0B','green':'0x0E','blue':'0x1B','alpha':'1.000'}}}])
    if verify:
        add(APP+'Support/iBuilder-LICENSE.txt',(root/'LICENSE').read_bytes())
        for locale in NETWORK:
            for file in ('InfoPlist','Localizable'):
                if APP+f'Localization/{locale}.lproj/{file}.strings' not in updates:
                    raise ValueError('Missing translated identity for '+locale+'/'+file)
    library=APP+'Library/LibraryView.swift'
    if not verify and not (root/library).exists():return
    source=get(library)
    source=once(source,'appMark(size: 34)','NXFusionMark(size: 38)')
    source=once(source,'Text("Bibliothèque")','Text(verbatim: "NXFusion")')
    source=section(source,'    @ViewBuilder\n    private func appMark(', '    private func addFile()', '')
    source=section(source,'    private var emptyCard:', '\n}\n', '''    private var emptyCard: some View {
        NXFusionWelcome(chooseFile: { addFile() }, chooseSource: { shelf.requestedTab = "Sources" })
    }''')
    # Keep sort and filters visible without requiring a tap on Search.
    source=once(source,'!allItems.isEmpty && !pad && (showSearch || hasActiveFilterOrSearch)','!allItems.isEmpty && !pad')
    anchor='    private var searchAndFilters: some View {'
    start=source.index('            HStack(',source.index(anchor))
    end=source.index('            ScrollView(.horizontal)',start)
    field='\n'.join('    '+line if line else '' for line in source[start:end].splitlines())
    updates[library]=(source[:start]+'            if showSearch || !searchText.isEmpty {\n'+field+
                      '            }\n'+source[end:]).encode()
    pad=APP+'Pad/PadShell.swift'
    updates[pad]=section(get(pad),'            Image(systemName: "hammer.fill")',
                         '            Text(verbatim: "NXFusion")','            NXFusionMark(size: 36)\n').encode()
    theme=APP+'App/Theme.swift'
    source=section(get(theme),'/// The palette','enum Theme {','')
    colors={'ground':'0B0E1B','surface':'181B32','raised':'262944','sheet':'101426',
            'text':'F5F5FF','accent':'B9AAFF','deepAccent':'AE9AFF','onAccent':'100F24'}
    for key,color in colors.items():
        pattern=r'(?m)^    static let '+key+r' = Color\(hex: 0x[0-9A-F]+\)$'
        source,n=re.subn(pattern,f'    static let {key} = Color(hex: 0x{color})',source)
        if n!=1:raise ValueError('Unexpected palette entry '+key)
    source=re.sub(r'(?m)^    /// (primary interactive accent|deeper amber|text on the accent|The ground: flat).*\n','',source)
    updates[theme]=source.encode()


def original_mobile_core(root, updates, get, verify):
    """Stage original native sources with their local header dependencies."""
    native = HERE.parent / 'native'
    dest = APP + 'NXFusionCore/'
    seen = set()
    def add(name, data):
        if (root / name).exists() or name in updates:
            raise ValueError('Unexpected native mobile source: ' + name)
        updates[name] = data
    def copy_native(rel):
        rel = Path(rel)
        src = (native / rel).resolve()
        src.relative_to(native.resolve())
        rel = src.relative_to(native.resolve()).as_posix()
        if rel in seen:
            return
        seen.add(rel)
        data = src.read_bytes()
        add(dest + rel, data)
        for include in re.findall(rb'^\s*#\s*include\s*"([^"]+)"', data, re.M):
            copy_native(Path(rel).parent / include.decode('utf-8'))
    for name in ('guest_kernel.hpp', 'runtime_texture.cpp'):
        copy_native(name)
    for name in ('FusionMobileCore.h', 'FusionMobileCore.cpp'):
        add(dest + name, (HERE / name).read_bytes())
    add(APP + 'Settings/NXFusionMobileLab.swift', (HERE / 'NXFusionMobileLab.swift').read_bytes())
    bridge = APP + 'Support/Bridging-Header.h'
    if verify or (root / bridge).is_file():
        source = get(bridge)
        if 'FusionMobileCore.h' in source:
            raise ValueError('Native bridge already present')
        updates[bridge] = (source.rstrip() + '\n#include "../NXFusionCore/FusionMobileCore.h"\n').encode()
    project = 'ios-app/project.yml'
    source = updates[project].decode()
    pattern = r'(?m)^([ \t]*)MARKETING_VERSION: "[^"]+"$'
    if re.search(r'(?m)^\s*CLANG_CXX_LANGUAGE_STANDARD:', source):
        raise ValueError('Review existing C++ language standard')
    source, count = re.subn(pattern, lambda m: m[0] + '\n' + m[1] + 'CLANG_CXX_LANGUAGE_STANDARD: "c++17"', source)
    if count != 1:
        raise ValueError('Unexpected native project settings')
    updates[project] = source.encode()
    catalog = json.loads((HERE.parent / 'upstream-games/catalog.json').read_text(encoding='utf-8'))
    if catalog.get('schema') != 1:
        raise ValueError('Unsupported homebrew catalog')
    info = APP + 'Support/Info.plist'
    plist = plistlib.loads(updates[info])
    plist['NXFusionHomebrewCatalog'] = [
        {'id': row['id'], 'name': row['name'], 'formats': ', '.join(row['formats']).upper(), 'status': row['status']}
        for row in catalog['entries']
    ]
    updates[info] = plistlib.dumps(plist, sort_keys=False)


def modifications(root,tracked,verify=True):
    check_pins(root)
    if verify:
        for path,sha in EXACT.items():
            if not (root/path).is_file() or blob((root/path).read_bytes())!=sha:raise ValueError('Unexpected upstream bytes: '+path)
    updates={}
    # Keep internal module names and upstream links/notices. Change the app-specific
    # identifier consistently (background task identifiers, URL name, verifier).
    for name in tracked:
        p=root/name
        if not name.startswith(('ios-app/','scripts/','crates/','app/','contracts/')) or not p.is_file() or p.is_symlink():continue
        if p.suffix.lower() not in ('.swift','.plist','.yml','.yaml','.sh','.rs','.c','.h','.cpp','.m','.mm','.py','.entitlements','.json','.strings','.toml'):continue
        b=p.read_bytes()
        # Keep translated keys and their Swift call sites in lockstep. Never rewrite
        # the wire protocol, signing identifiers for game exports or crate names.
        if (name.startswith(APP) and p.suffix in ('.strings','.swift','.plist')) or name in (
            'crates/ibuilder-export/src/lib.rs','crates/ibuilder-pipeline/src/shaders.rs'):
            original=b
            b=b.replace(b'iBuilderNX', b'NXFusion')
            if p.name=='InfoPlist.strings':
                locale=p.parent.name.split('.')[0]
                b=replace_network_notice(b,locale)
            if original!=b:updates[name]=b
        if OLD.encode() in b:
            try:s=b.decode('utf-8')
            except UnicodeError:raise ValueError('Unexpected nontext identifier in '+name) from None
            updates[name]=s.replace(OLD,NEW).encode()
    def get(name):return updates.get(name,(root/name).read_bytes()).decode()
    name='ios-app/project.yml'
    s=once(get(name),'MARKETING_VERSION: "0.2.2"','MARKETING_VERSION: "'+PINS['mobile_version']+'"')
    updates[name]=s.encode()
    name='ios-app/HyperCore/Support/Info.plist'
    d=plistlib.loads(get(name).encode());d['CFBundleDisplayName']='NXFusion';d['CFBundleName']='NXFusion';d['IBNXReportEmail']=''
    d['NSLocalNetworkUsageDescription']=NETWORK['en']
    d['UILaunchScreen']={'UIImageName':'FusionMark','UIColorName':'FusionGround'}
    d['NXFusionEngineInfo']={k:PINS[k] for k in (
        'mobile_version','mobile_chain','mobile_nxnative','mobile_nx2apple',
        'reviewed_latest_chain','reviewed_latest_nxnative','reviewed_latest_nx2apple')}
    updates[name]=plistlib.dumps(d,sort_keys=False)
    name='scripts/verify-ipa.sh'
    updates[name]=once(get(name),'EXPECT_NAME="iBuilderNX"','EXPECT_NAME="NXFusion"').encode()
    name='ios-app/HyperCore/Settings/SettingsHome.swift'
    anchor='            SectionLabel(title: "Diagnostics")'
    updates[name]=once(get(name),anchor,'            NXFusionMobileLab()\n            NXFusionCompatibilityCard()\n            SectionLabel(title: "Game profile updates")\n            UpstreamProfilesCard()\n'+anchor).encode()
    new='ios-app/HyperCore/Settings/NXFusionCompatibilityCard.swift'
    if (root/new).exists():raise ValueError('Compatibility source already exists')
    updates[new]=(HERE/'NXFusionCompatibilityCard.swift').read_bytes()
    online="ios-app/HyperCore/Settings/NXFusionOnline.swift"
    if (root/online).exists():raise ValueError("Online source already exists")
    updates[online]=(HERE/"NXFusionOnline.swift").read_bytes()
    swift='ios-app/HyperCore/Library/GameSettingsCard.swift'
    rust='crates/ibuilder-pipeline/src/settings.rs'
    if verify or swift in tracked or rust in tracked:
        updates[swift],updates[rust]=network_settings(get(swift),get(rust))
    editor='ios-app/HyperCore/Library/TouchLayoutEditor.swift'
    if verify or editor in tracked:
        anchor='            sliderRow("Taille", value: Binding('
        menu='''            HStack {
            Menu {
                ForEach(T.FusionPreset.allCases, id: \\.self) { preset in
                    Button(preset.title) {
                        guard let moves = T.fusionPreset(preset, screen: screen, scale: sizeScale, stick: stickPlace) else {
                            error = "This preset does not fit the current screen."
                            return
                        }
                        fusionPresetHistory.apply(moves, to: &layout, set: set)
                        selected = nil
                        error = nil
                    }
                }
            } label: {
                Label("Controller presets", systemImage: "gamecontroller")
                    .font(Theme.body(13, .semibold)).foregroundStyle(accent)
            }
            .disabled(interacting)
            .accessibilityIdentifier("nxfusion-touch-presets")
            Spacer()
            Button("Undo preset") {
                fusionPresetHistory.undo(&layout, set: set)
                selected = nil
                error = nil
            }
            .font(Theme.body(13, .semibold)).foregroundStyle(accent)
            .disabled(interacting || !fusionPresetHistory.canUndo(set))
            .accessibilityIdentifier("nxfusion-touch-preset-undo")
            }
'''
        source=once(get(editor),'    @State private var padOpacity = 1.0',
                    '    @State private var padOpacity = 1.0\n    @State private var fusionPresetHistory = TouchLayoutLogic.FusionPresetHistory()')
        updates[editor]=once(source,anchor,menu+anchor).encode()
        new='ios-app/HyperCore/Library/NXFusionTouchPresets.swift'
        if (root/new).exists():raise ValueError('Controller preset source already exists')
        updates[new]=(HERE/'NXFusionTouchPresets.swift').read_bytes()
    identity(root,updates,get,verify)
    original_mobile_core(root,updates,get,verify)
    return updates

def prepare(dest):
    dest=Path(dest).resolve()
    if dest.exists():raise ValueError('Choose a new directory; existing workspaces are not overwritten')
    dest.mkdir(parents=True)
    subprocess.run(['git','-C',str(dest),'init'],check=True)
    git(dest,'config','core.autocrlf','false')
    git(dest,'remote','add','origin',REPO)
    subprocess.run(['git','-C',str(dest),'fetch','--depth=1','--no-tags','origin',BASE],check=True)
    git(dest,'checkout','--detach','FETCH_HEAD')
    if git(dest,'rev-parse','HEAD').decode().strip()!=BASE:raise ValueError('Wrong source revision')
    if git(dest,'status','--porcelain'):raise ValueError('Checkout is not clean')
    tracked=git(dest,'ls-files','-z').decode().strip('\0').split('\0')
    updates=modifications(dest,tracked)
    for name,data in updates.items():
        target=dest/name
        target.resolve().relative_to(dest)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    print(f'Prepared {len(updates)} files in isolated mobile checkout: {dest}')
    print('Underlying engine and third-party attribution retained. No game IPA has been built.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dest');a=p.parse_args()
    try:prepare(a.dest)
    except (OSError,ValueError,subprocess.CalledProcessError) as e:p.exit(1,f'Preparation stopped: {e}\n')
