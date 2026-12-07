"""NXFusion Studio 0.36 Beta. Local build integration and optional private cloud builds; no bundled games."""
import json, sys, threading, tempfile, os, platform
import local_build
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QObject, QSize, QRectF
from PySide6.QtGui import QPixmap, QPainter, QColor, QLinearGradient, QFont, QIcon, QTextCursor, QPainterPath
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,QComboBox,QFileDialog,QListWidget,QListWidgetItem,QStackedWidget,QFrame,QFormLayout,QCheckBox,QMessageBox,QPlainTextEdit,QProgressBar,QSplitter,QInputDialog,QSizePolicy,QScrollArea,QSlider)
from library_store import Library
from artwork import ArtworkClient
from desktop_core import gh, private_repo, dispatch_args, download
from game_import import file_sha256, FORMATS
from benchmark import compare
from runtime_log import analyze
from mac_build import build_mac, launch_mac, require_mac
from appearance import THEMES, DEFAULT, normalize, stylesheet, background_path
from appearance_qt import Backdrop, import_background

STYLE=stylesheet(DEFAULT)

def art(item, width=260,height=146, field='cover'):
    pix=QPixmap()
    if item and (item.get(field) or item.get('cover') or item.get('icon')):
        p=Path(item.get(field) or item.get('cover') or item.get('icon'))
        if p.is_file() and p.stat().st_size <= 8*1024*1024:
            from PySide6.QtGui import QImageReader
            reader=QImageReader(str(p)); size=reader.size()
            if size.isValid() and size.width()*size.height()<=40_000_000:
                pix=QPixmap.fromImage(reader.read())
    if not pix.isNull():
        pix=pix.scaled(width,height,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
        return pix.copy((pix.width()-width)//2,(pix.height()-height)//2,width,height)
    pix=QPixmap(width,height); painter=QPainter(pix); g=QLinearGradient(0,0,width,height);g.setColorAt(0,QColor('#303030'));g.setColorAt(1,QColor('#111111'));painter.fillRect(pix.rect(),g);painter.setPen(QColor('#eeeeee'));painter.setFont(QFont('Arial',max(16,height//4),QFont.Bold));painter.drawText(pix.rect(),Qt.AlignCenter,((item or {}).get('name','NX')[:2]).upper());painter.end();return pix

def label(text,name=''):
    w=QLabel(text);w.setWordWrap(True);w.setObjectName(name);w.setTextFormat(Qt.PlainText);return w

def button(text,slot,primary=False):
    b=QPushButton(text);b.clicked.connect(slot)
    if primary:b.setObjectName('primary')
    return b

class Hero(QFrame):
    def __init__(self):
        super().__init__(); self.setObjectName('hero'); self.game=None; self.setMinimumHeight(280)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding); self._cache_key=None; self._cache_pix=None
    def paintEvent(self,event):
        p=QPainter(self); w,h=self.width(),self.height()
        if w<=0 or h<=0: p.end();return
        p.setRenderHint(QPainter.Antialiasing);clip=QPainterPath();clip.addRoundedRect(QRectF(self.rect()),18,18);p.setClipPath(clip)
        key=(w,h,(self.game or {}).get('name'),(self.game or {}).get('hero'),(self.game or {}).get('cover'),(self.game or {}).get('icon'))
        if key!=self._cache_key:
            self._cache_pix=art(self.game,w,h,'hero');self._cache_key=key
        if self.game:
            p.drawPixmap(0,0,self._cache_pix)
        else:
            p.fillRect(self.rect(),QColor(0,0,0,75))
        g=QLinearGradient(0,0,w,0);g.setColorAt(0,QColor(0,0,0,235));g.setColorAt(.43,QColor(0,0,0,150));g.setColorAt(1,QColor(0,0,0,15));p.fillRect(self.rect(),g)
        g=QLinearGradient(0,0,0,h);g.setColorAt(0,QColor(0,0,0,0));g.setColorAt(.65,QColor(0,0,0,5));g.setColorAt(1,QColor(0,0,0,205));p.fillRect(self.rect(),g);p.end()

class Worker(QObject):
    done=Signal(object,object)

class Studio(QMainWindow):
    def __init__(self,store=None):
        super().__init__();self.store=store or Library();self.selected=None;self.busy=False;self.runs=[];self.runs_repo='';self.bridge=Worker();self.bridge.done.connect(self.finish);self.callback=None
        self.setWindowTitle('NXFusion Studio · 0.36 Beta'); self.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets/nxfusion.png")));self.resize(1240,820);self.setMinimumSize(940,700);self.setAcceptDrops(True)
        self.appearance=normalize(self.store.settings.get("appearance"));root=Backdrop(self.store.root);self.backdrop=root;self.setCentralWidget(root);v=QVBoxLayout(root);v.setContentsMargins(22,18,22,16);v.setSpacing(15)
        toolbar=QFrame();toolbar.setObjectName('toolbar');top=QHBoxLayout(toolbar);top.setContentsMargins(16,9,16,9);top.setSpacing(7);top.addWidget(label('NXFusion','brand'));top.addWidget(label('0.36 BETA','muted'));top.addStretch();self.nav={};self.stack=QStackedWidget()
        for n in ('Library','Local Build','Import','Performance','Settings'):
            b=button(n,lambda _,n=n:self.show_page(n));b.setCheckable(True);self.nav[n]=b;top.addWidget(b)
        top.addWidget(button('+ Import game',self.import_dialog,True));v.addWidget(toolbar);v.addWidget(self.stack,1)
        self.pages={};self.make_library();self.make_build();self.make_mac();self.make_local();self.make_import();self.make_performance();self.make_settings();self.make_appearance()
        foot=QHBoxLayout();self.status=label('Local library · Ready','muted');foot.addWidget(self.status,1);foot.addWidget(label('LOCAL BUILDS  /  IPA & APP','muted'));v.addLayout(foot);self.refresh_library();self.show_page('Library');self.apply_appearance()
    def page(self,name):
        w=QWidget();w.setObjectName('page');l=QVBoxLayout(w);l.setContentsMargins(0,0,0,0);l.setSpacing(12)
        if name in ('Settings','Appearance','Local Build'):
            scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.viewport().setAutoFillBackground(False);scroll.setWidget(w);self.pages[name]=self.stack.addWidget(scroll)
        else:self.pages[name]=self.stack.addWidget(w)
        return l
    def show_page(self,name):
        self.stack.setCurrentIndex(self.pages[name]);[b.setChecked(k==name or (name=="Appearance" and k=="Settings")) for k,b in self.nav.items()]
    def make_library(self):
        l=self.page('Library');top=QHBoxLayout();top.addWidget(label('Your collection','heading'));top.addStretch();self.search=QLineEdit();self.search.setPlaceholderText('Search games or title ID');self.search.textChanged.connect(self.refresh_library);top.addWidget(self.search);l.addLayout(top)
        self.hero=Hero();col=QVBoxLayout(self.hero);col.setContentsMargins(30,25,30,28);col.addStretch();self.hero_title=label('Import your first game','heroTitle');col.addWidget(self.hero_title);self.hero_meta=label('Add an owned package or a finished IPA.','heroMeta');col.addWidget(self.hero_meta);row=QHBoxLayout();self.primary_action=button('▶  Build Game',self.primary_selected,True);row.addWidget(self.primary_action);row.addWidget(button('Find artwork',self.find_art));row.addWidget(button('Change cover',self.change_art));row.addWidget(button('Locate file',self.locate));row.addWidget(button('Remove',self.remove));row.addStretch();col.addLayout(row);l.addWidget(self.hero,3)
        bar=QHBoxLayout();bar.addWidget(label('Recently added','section'));bar.addStretch();bar.addWidget(button('Refresh artwork',self.find_art));l.addLayout(bar);self.cards=QListWidget();self.cards.setObjectName("gameCards");self.cards.setSpacing(6);self.cards.setWordWrap(True);self.cards.setViewMode(QListWidget.IconMode);self.cards.setResizeMode(QListWidget.Adjust);self.cards.setMovement(QListWidget.Static);self.cards.setIconSize(QSize(248,140));self.cards.setGridSize(QSize(270,182));self.cards.currentItemChanged.connect(self.select_card);self.cards.setMinimumHeight(204);l.addWidget(self.cards,2)
    def make_import(self):
        l=self.page('Import');l.addWidget(label('Add your games','heading'));l.addWidget(label('Drop a game file anywhere, or select a file. SteamGridDB retrieves artwork by game name only.','muted'));l.addWidget(button('Choose game package or IPA',self.import_dialog,True));l.addWidget(button('Import macOS .app',self.import_mac_app));l.addStretch()
    def client(self):
        return ArtworkClient(self.art_key.text() or os.environ.get('STEAMGRIDDB_API_KEY',''), self.store.root/'artwork')
    def find_art(self):
        if not self.selected:return
        game=self.selected.copy();title,ok=QInputDialog.getText(self,'SteamGridDB','Search game title:',text=game['name'])
        if not ok or not title.strip():return
        try:client=self.client()
        except ValueError as e:return self.error(e)
        def choose(matches):
            if not matches:return self.error('No matching games found.')
            options=[f'{name} · #{ident}' for ident,name in matches];choice,ok=QInputDialog.getItem(self,'Select game','Choose the correct edition:',options,0,False)
            if ok:self.fetch_art(game,client,matches[options.index(choice)][0])
        self.task(lambda:client.search(title),choose)
    def fetch_art(self,game,client,ident=None):
        def work():return client.assets(ident if ident is not None else client.exact_id(game['name']))
        def done(assets):
            for i in self.store.items:
                if i['path']==game['path']:
                    if i.get('sgdb_id') and i['sgdb_id']!=assets['sgdb_id']:
                        for key in ('hero','icon','cover'):
                            if i.pop(key+'_source',None):i.pop(key,None)
                    i.update(assets)
            self.store.save();self.refresh_library()
            if getattr(self,'source',None) and self.source['path']==game['path']:
                self.source.update(assets);self.build_art.setPixmap(art(self.source,150,84,'icon'))
            self.log.appendPlainText('SteamGridDB artwork cached locally.')
        self.task(work,done)
    def refresh_library(self,*_):
        prev=(self.selected or {}).get('path');self.cards.clear(); chosen=None
        for game in self.store.search(self.search.text()):
            item=QListWidgetItem(QIcon(art(game,248,140)),game['name']);item.setData(Qt.UserRole,game);self.cards.addItem(item)
            if game['path']==prev:chosen=item
        if self.cards.count():self.cards.setCurrentItem(chosen or self.cards.item(0))
        else:self.selected=None;self.render_hero()
    def select_card(self,item,old):
        self.selected=item.data(Qt.UserRole) if item else None;self.render_hero()
    def render_hero(self):
        game=self.selected;self.primary_action.setText('▶  Play on Mac' if game and game['kind']=='app' else ('Locate IPA' if game and game['kind']=='ipa' else '▶  Build Game'));self.hero.game=game;self.hero.update();self.hero_title.setText(game['name'] if game else 'Import your first game');self.hero_meta.setText('  ·  '.join([game['kind'].upper(),game.get('title_id') or 'Title ID not detected','Package verified / gameplay untested' if game.get('verified') else 'Beta · not device verified']) if game else 'Your own game files stay on this computer.')
    def import_dialog(self):
        p,_=QFileDialog.getOpenFileName(self,'Import game or IPA','','Game packages (*.nsp *.xci *.nsz *.xcz *.nup *.nx *.zip *.ipa);;All files (*)')
        if p:self.add(p)
    def add(self,p):
        try:
            game=self.store.add(p);self.selected=game;self.refresh_library();self.show_page('Library');self.status.setText('Imported locally · no upload performed')
            if not self.busy and not game.get('hero') and (self.art_key.text() or os.environ.get('STEAMGRIDDB_API_KEY')):self.fetch_art(game,self.client())
        except Exception as e:self.error(e)
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        for url in e.mimeData().urls():
            if url.isLocalFile():self.add(url.toLocalFile())
    def change_art(self):
        if not self.selected:return
        p,_=QFileDialog.getOpenFileName(self,'Select local artwork','','Images (*.png *.jpg *.jpeg *.webp)')
        if p:
            for i in self.store.items:
                if i['path']==self.selected['path']:i['cover']=p;i.pop('cover_source',None)
            self.store.save();self.refresh_library()
    def remove(self):
        if self.selected and QMessageBox.question(self,'Remove entry','Remove from library? The original file stays on disk.')==QMessageBox.Yes:self.store.remove(self.selected['path']);self.refresh_library()
    def locate(self):
        if self.selected:
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.selected['path']).parent)))
    def use_selected(self):
        if not self.selected:return
        if self.selected['kind'] not in FORMATS:self.error('Import the original source package to rebuild, not a finished IPA.');return
        self.source=self.selected.copy();self.title.setText(self.source.get('title_id',''));self.fmt.setCurrentText(self.source['kind']);self.source_name.setText(self.source['name']);self.build_art.setPixmap(art(self.source,150,84,'icon'));self.show_page('Builds')
        if not self.busy and not self.source.get('hero') and (self.art_key.text() or os.environ.get('STEAMGRIDDB_API_KEY')):
            try:self.fetch_art(self.source,self.client())
            except ValueError as e:self.error(e)
    def primary_selected(self):
        if self.selected and self.selected['kind']=='app':
            self.play_mac()
        elif self.selected and self.selected['kind']=='ipa':self.locate()
        else:
            if self.selected and self.selected['kind'] in FORMATS:
                self.local_source.setText(self.selected['path']);self.local_title.setText(self.selected.get('title_id',''))
            self.show_page('Local Build')
    def play_mac(self):
        if not self.selected or self.selected['kind']!='app':return self.error('Select an installed macOS game app.')
        try:
            require_mac()
            if QMessageBox.question(self,'Open Mac game','Open this trusted local application? macOS security checks still apply.') != QMessageBox.Yes:return
            path=self.selected['path'];self.task(lambda:launch_mac(path),lambda _:self.log.appendPlainText('Launch requested; gameplay not verified.'))
        except Exception as e:self.error(e)
    def import_mac_app(self):
        # Native Finder dialogs can treat app bundles as files; Qt directory dialog permits explicit selection.
        p=QFileDialog.getExistingDirectory(self,'Select a macOS .app bundle',options=QFileDialog.DontUseNativeDialog|QFileDialog.ShowDirsOnly)
        if p:
            if Path(p).suffix.lower()!='.app':return self.error('Select the .app directory itself.')
            self.add(p)
    def make_mac(self):
        l=self.page('Mac Games');l.addWidget(label('Native Mac game builder','heading'))
        l.addWidget(label('Apple Silicon only. Uses a locally prepared pinned nxnative checkout and Python environment. No cloud upload. See MAC-SETUP.md.','muted'))
        form=QFormLayout();self.mac_engine=QLineEdit(self.store.settings.get('mac_engine',''));self.mac_python=QLineEdit(self.store.settings.get('mac_python',''));self.mac_source=QLineEdit();self.mac_keys=QLineEdit();self.mac_title=QLineEdit();self.mac_version=QLineEdit('auto')
        self.mac_keys.setEchoMode(QLineEdit.Password)
        for title,field in [('Prepared engine folder',self.mac_engine),('Python executable (venv)',self.mac_python),('Owned game file or folder',self.mac_source),('Own key file (if required)',self.mac_keys),('Title ID (optional)',self.mac_title),('Game version',self.mac_version)]:form.addRow(title,field)
        l.addLayout(form)
        row=QHBoxLayout();row.addWidget(button('Select game file',self.choose_mac_file));row.addWidget(button('Select game folder',self.choose_mac_folder));row.addWidget(button('Import finished .app',self.import_mac_app));l.addLayout(row)
        l.addWidget(button('Build for Mac',self.start_mac,True));l.addWidget(label('Build output and private log are saved to a new local folder. Successful packaging does not establish gameplay.','muted'))
        l.addWidget(button('Open local build folder',self.open_mac_folder));l.addStretch()
    def choose_mac_file(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose owned game','','Game packages (*.nsp *.xci *.nsz *.xcz *.nup *.nx *.zip)')
        if p:self.mac_source.setText(p)
    def choose_mac_folder(self):
        p=QFileDialog.getExistingDirectory(self,'Choose owned game folder')
        if p:self.mac_source.setText(p)
    def use_mac_source(self):
        if self.selected and self.selected['kind'] in FORMATS:
            self.mac_source.setText(self.selected['path']);self.mac_title.setText(self.selected.get('title_id',''))
        self.show_page('Mac Games')
    def open_mac_folder(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        p=self.store.root/'mac-builds';p.mkdir(parents=True,exist_ok=True);QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    def start_mac(self):
        try:
            require_mac()
            if self.busy:return self.error('Another action is running.')
            engine,python,source,keys,title,version=[f.text().strip() for f in (self.mac_engine,self.mac_python,self.mac_source,self.mac_keys,self.mac_title,self.mac_version)]
            if not all((engine,python,source)):raise ValueError('Enter the prepared engine, Python executable and owned game source.')
            if QMessageBox.question(self,'Local Mac build','Build with your trusted local engine? Game files and keys remain local.')!=QMessageBox.Yes:return
            self.store.settings.update(mac_engine=engine,mac_python=python);self.store.save()
            root=self.store.root/'mac-builds';root.mkdir(parents=True,exist_ok=True)
            folder=Path(tempfile.mkdtemp(prefix='game-',dir=root));output=folder/'Game.app'
            self.mac_keys.clear();self.log.appendPlainText('Local Mac build log: '+str(folder/'mac-build.log'))
            def done(app):
                item=self.store.add(app);self.selected=item;self.refresh_library();self.show_page('Library');self.log.appendPlainText('Mac app packaged: '+str(app));self.status.setText('Mac game packaged · playtest required')
            self.task(lambda:build_mac(engine,python,source,output,keys or None,title,version),done)
        except Exception as e:self.error(e)
    def make_local(self):
        l=self.page('Local Build');l.addWidget(label('Build a game locally','heading'))
        l.addWidget(label('No GitHub account, repository or game upload. First-time engine downloads require internet.','muted'))
        outer=l;panel=QFrame();panel.setObjectName('panel');l=QVBoxLayout(panel);l.setContentsMargins(18,16,18,16);l.setSpacing(8);l.addWidget(label('Game configuration','section'));outer.addWidget(panel)
        self.local_root=self.store.root/'local-engine'
        form=QFormLayout();self.local_source=QLineEdit();self.local_source.setReadOnly(True);self.local_keys=QLineEdit();self.local_keys.setEchoMode(QLineEdit.Password);self.local_title=QLineEdit();self.local_version=QLineEdit('auto');self.local_target=QComboBox();self.local_target.addItem('iPhone / iPad (.ipa)','ios')
        if platform.system()=='Darwin' and platform.machine()=='arm64':self.local_target.addItem('This Mac (.app)','mac-app')
        self.local_engine=QComboBox();self.local_engine.addItem('NXFusion managed engine','fusion')
        if platform.system()=='Darwin' and platform.machine()=='arm64':
            self.local_engine.addItem('Newer Mac game profiles','recent-mac')
            self.local_engine.currentIndexChanged.connect(self.local_engine_changed)
        form.addRow('Engine',self.local_engine)
        for name,w in [('Game file or folder',self.local_source),('Target',self.local_target),('Own key file (if needed)',self.local_keys),('Title ID (optional)',self.local_title),('Version',self.local_version)]:form.addRow(name,w)
        l.addLayout(form);r=QHBoxLayout();r.addWidget(button('Choose game file',lambda:self.local_choose(False)));r.addWidget(button('Choose game folder',lambda:self.local_choose(True)));r.addWidget(button('Choose key file',self.local_choose_key));l.addLayout(r)
        r=QHBoxLayout();r.addWidget(button('Set up local engine',self.local_setup));r.addWidget(button('Check tools',self.local_check));r.addWidget(button('Setup guide',self.local_guide));l.addLayout(r)
        if platform.system()=='Windows':
            r=QHBoxLayout();r.addWidget(button('Select Metal tools',lambda:self.local_tool('metal_dir')));r.addWidget(button('Select iPhoneOS SDK',lambda:self.local_tool('ios_sdk')));r.addWidget(button('Test Windows shaders',self.local_check));l.addLayout(r)
            l.addWidget(label('Windows: install the official Apple Metal tools and select your authorized iPhoneOS SDK. Check tools compiles a test shader before a game build.','muted'))
        l.addWidget(button('Build Game',self.local_start,True));r=QHBoxLayout();r.addWidget(button('Open output folder',self.local_open));r.addWidget(button('Refresh log',self.local_refresh));l.addLayout(r)
        l=outer;l.addWidget(label('Build activity','section'));self.local_log=QPlainTextEdit();self.local_log.setReadOnly(True);self.local_log.setMinimumHeight(140);l.addWidget(self.local_log,1);self.local_logfile=None
        from PySide6.QtCore import QTimer
        self.local_timer=QTimer(self);self.local_timer.timeout.connect(self.local_refresh);self.local_timer.start(1500)
    def local_engine_changed(self,*_):
        if self.local_engine.currentData()=='recent-mac':
            self.local_target.setCurrentIndex(self.local_target.findData('mac-app'))
            self.status.setText('Newer Mac engine: Elden Ring / Xenoblade 3 profiles; separate checkout')
    def local_choose(self,folder):
        p=QFileDialog.getExistingDirectory(self,'Choose owned game folder') if folder else QFileDialog.getOpenFileName(self,'Choose owned game','','Game packages (*.nsp *.xci *.nsz *.xcz *.nup *.nx)')[0]
        if p:self.local_source.setText(p);self.local_title.clear()
    def local_choose_key(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose your own local key file')
        if p:self.local_keys.setText(p)
    def local_guide(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl('https://github.com/lobenobeb-stack/NXFusion/blob/main/LOCAL-SETUP.md'))
    def local_refresh(self):
        if self.local_logfile and self.local_logfile.is_file():
            try:
                with self.local_logfile.open('rb') as f:
                    f.seek(max(0,self.local_logfile.stat().st_size-65536));body=f.read().decode('utf-8',errors='replace')
                if body!=self.local_log.toPlainText():self.local_log.setPlainText(body);self.local_log.moveCursor(QTextCursor.End)
            except OSError:pass
    def local_setup(self):
        if self.busy:return self.error('Another action is running.')
        if QMessageBox.question(self,'Local engine setup','Download the pinned engine and Python dependencies? On Windows, install missing LLVM, .NET and zstd using verified upstream downloads. Apple tools and SDK must be supplied separately. No game files are uploaded.')!=QMessageBox.Yes:return
        try:
            mode=self.local_engine.currentData();system=local_build.host()
            self.local_logfile=local_build.engine_log(self.local_root,system,mode,'setup.log');self.local_log.setPlainText('Setting up local engine…');self.task(lambda:local_build.setup(self.local_root,mode),lambda _:self.local_refresh())
        except Exception as e:self.error(e)
    def local_tool(self,key):
        if self.busy:return self.error('Another action is running.')
        p=QFileDialog.getExistingDirectory(self,'Select installed Metal tools' if key=='metal_dir' else 'Select iPhoneOS SDK folder')
        if p:
            try:local_build.configure_windows_tool(self.local_root,key,p);self.status.setText('Tool path saved · run Test Windows shaders')
            except Exception as e:self.error(e)
    def local_check(self):
        if self.busy:return self.error('Another action is running.')
        try:
            mode=self.local_engine.currentData();system=local_build.host()
            self.local_logfile=local_build.engine_log(self.local_root,system,mode,'tools.log');self.task(lambda:local_build.check_tools(self.local_root,mode),lambda _:self.local_refresh())
        except Exception as e:self.error(e)
    def local_open(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        root=self.store.root/'local-builds';root.mkdir(parents=True,exist_ok=True);QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))
    def local_start(self):
        if self.busy:return self.error('Another action is running.')
        try:
            system=local_build.host();source=self.local_source.text().strip();keys=self.local_keys.text().strip();title=self.local_title.text().strip();version=self.local_version.text().strip();target=self.local_target.currentData()
            if not source:raise ValueError('Choose your game first.')
            mode=self.local_engine.currentData();local_build.validate_target(system,target,mode)
            _,engine,python=local_build.paths(self.local_root,system,mode)
            if not python.is_file() or not (engine/'scripts/build_ipa_from_nsp.py').is_file():raise ValueError('Click Set up local engine first. See Setup guide for required tools.')
            root=self.store.root/'local-builds';root.mkdir(parents=True,exist_ok=True);folder=Path(tempfile.mkdtemp(prefix='game-',dir=root));output=folder/('nxfusion.ipa' if target=='ios' else 'Game.app')
            self.local_logfile=folder/'local-build.log';self.local_log.setPlainText('Starting local build…');self.local_keys.clear()
            def done(path):
                self.store.add(path);self.refresh_library();self.show_page('Library');self.status.setText('Local package built · device test required')
            self.task(lambda:local_build.build(self.local_root,source,output,target,keys,title,version,mode),done)
        except Exception as e:self.error(e)
    def make_build(self):
        l=self.page('Builds');l.addWidget(label('Optional private cloud builds','heading'));self.source=None
        split=QSplitter();left=QFrame();left.setObjectName('panel');a=QVBoxLayout(left);a.setContentsMargins(18,18,18,18);r=QHBoxLayout();self.build_art=QLabel();self.build_art.setPixmap(art(None,150,84));r.addWidget(self.build_art);self.source_name=label('Select an imported game','heading');r.addWidget(self.source_name,1);a.addLayout(r);a.addWidget(button('Choose source package',self.choose_source));form=QFormLayout();self.title=QLineEdit();self.title.setPlaceholderText('16-digit base title ID');self.chip=QComboBox();self.chip.addItems(['a20','a19','a18','a17-pro','a17-plus','a16','a15','a14']);self.fmt=QComboBox();self.fmt.addItems(list(FORMATS));self.version=QLineEdit('auto');self.runner=QComboBox();self.runner.addItems(['xcode-27','xcode-27-xlarge','nxnative-mac']);self.preflight=QCheckBox('Preflight only (no IPA)');form.addRow('Title ID',self.title);form.addRow('Target chip',self.chip);form.addRow('Input format',self.fmt);form.addRow('Game version',self.version);form.addRow('Mac runner',self.runner);a.addLayout(form);a.addWidget(self.preflight);a.addWidget(label('Output: nxfusion.ipa\nPrivate GAME_ARCHIVE_URL must point to this exact source file.','muted'));a.addWidget(button('Start build',self.start_build,True));a.addStretch();split.addWidget(left)
        right=QFrame();right.setObjectName('panel');b=QVBoxLayout(right);b.setContentsMargins(18,18,18,18);b.addWidget(label('Build activity','heading'));row=QHBoxLayout();row.addWidget(button('Refresh runs',self.refresh_runs));row.addWidget(button('Build stages',self.run_stages));row.addWidget(button('Download IPA',self.get_ipa,True));b.addLayout(row);self.runlist=QListWidget();b.addWidget(self.runlist,1);self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumHeight(180);b.addWidget(self.log);self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);self.progress.setTextVisible(False);b.addWidget(self.progress);split.addWidget(right);split.setSizes([420,700]);l.addWidget(split,1)
    def choose_source(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose owned source','','Game packages (*.nsp *.xci *.nsz *.xcz *.nup *.nx *.zip)')
        if p:self.add(p);self.use_selected()
    def error(self,e):self.status.setText('Action failed');QMessageBox.warning(self,'NXFusion Beta',str(e))
    def task(self,fn,callback=None):
        if self.busy:return self.error('Another action is running.')
        self.busy=True;self.callback=callback;self.progress.setRange(0,0);self.status.setText('Working…')
        def work():
            try:self.bridge.done.emit(fn(),None)
            except Exception as e:self.bridge.done.emit(None,str(e))
        threading.Thread(target=work,daemon=True).start()
    def finish(self,result,error):
        self.busy=False;self.progress.setRange(0,1);self.progress.setValue(0)
        if error:self.log.appendPlainText(error);self.error(error);return
        try:
            if self.callback:self.callback(result)
            elif result:self.log.appendPlainText(str(result))
            if not self.busy:self.status.setText('Ready')
        except Exception as e:self.error(e)
    def start_build(self):
        repo=self.repo.text().strip();title=self.title.text().strip();chip=self.chip.currentText();fmt=self.fmt.currentText();ver=self.version.text().strip();runner=self.runner.currentText();pre=self.preflight.isChecked();source=self.source
        try:dispatch_args(repo,title,chip,fmt,ver,runner,pre)
        except Exception as e:return self.error(e)
        if not pre and (not source or source['kind']!=fmt):return self.error('Choose the exact original source package first.')
        if not pre and QMessageBox.question(self,'Private build source','Confirm your private GAME_ARCHIVE_URL points to the exact file selected here. The build will verify its SHA-256. No local file is uploaded by this launcher.')!=QMessageBox.Yes:return
        def run():
            private_repo(repo);sha=file_sha256(source['path']) if not pre else '';args=dispatch_args(repo,title,chip,fmt,ver,runner,pre,sha);gh(*args);return 'Build submitted to GitHub. Refresh runs to see its actual status.'
        self.task(run)
    def refresh_runs(self):
        repo=self.repo.text().strip()
        def run():
            private_repo(repo);return json.loads(gh('run','list','--repo',repo,'--workflow','build.yml','--limit','30','--json','databaseId,status,conclusion,displayTitle,createdAt'))
        def done(runs):
            self.runs_repo=repo;self.runlist.clear()
            for run in runs:
                item=QListWidgetItem(f"#{run['databaseId']}  |  {run['status']} {run.get('conclusion','')}  |  {run['createdAt']}");item.setData(Qt.UserRole,run);self.runlist.addItem(item)
        self.task(run,done)
    def run_stages(self):
        item=self.runlist.currentItem()
        if not item:return self.error('Select a build first.')
        repo=self.runs_repo;run=item.data(Qt.UserRole)
        def work():
            private_repo(repo)
            return json.loads(gh('run','view',str(run['databaseId']),'--repo',repo,'--json','status,conclusion,jobs'))
        def done(result):
            lines=[f"Run #{run['databaseId']} · {result['status']} · {result.get('conclusion','')}"]
            for job in result.get('jobs',[]):
                lines.append(job['name'])
                for step in job.get('steps',[]):
                    lines.append(f"  {step['name']} — {step['status']} {step.get('conclusion','')}")
            self.log.setPlainText('\n'.join(lines))
        self.task(work,done)
    def get_ipa(self):
        item=self.runlist.currentItem()
        if not item:return self.error('Select a completed build.')
        repo=self.runs_repo;run=item.data(Qt.UserRole);dest=QFileDialog.getExistingDirectory(self,'Choose output folder')
        if dest:
            def done(p):self.store.add(p,True,json.loads((p.parent/'build-report.json').read_text()));self.refresh_library();self.log.appendPlainText('Verified IPA: '+str(p));self.status.setText('Downloaded · device test required')
            self.task(lambda:download(repo,run['databaseId'],dest),done)
    def make_performance(self):
        l=self.page('Performance');l.addWidget(label('Compare runtime logs','heading'));l.addWidget(label('Match device, title, game version, scene and settings before comparing. No automatic performance claims.','muted'));self.perf=QPlainTextEdit();self.perf.setReadOnly(True);l.addWidget(button('Select two guest logs',self.compare_logs,True));l.addWidget(self.perf,1)
    def compare_logs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Choose baseline and candidate logs','','Logs (*.txt *.log);;All files (*)')
        if len(paths)!=2:return
        self.task(lambda:compare(analyze(Path(paths[0]).read_text(encoding="utf-8",errors="replace").splitlines()),analyze(Path(paths[1]).read_text(encoding="utf-8",errors="replace").splitlines())),lambda r:self.perf.setPlainText(json.dumps(r,indent=2)))
    def make_settings(self):
        l=self.page('Settings');l.addWidget(label('Settings','heading'));l.addWidget(button('Appearance · themes & custom backgrounds',lambda:self.show_page('Appearance'),True));l.addWidget(label('Workspace','section'));self.repo=QLineEdit(self.store.settings.get('repo',''));self.repo.setPlaceholderText('owner/private-builder');l.addWidget(label('Optional cloud builds only — private GitHub repository','muted'));l.addWidget(self.repo);l.addWidget(label('SteamGridDB API key (session only)','muted'));self.art_key=QLineEdit();self.art_key.setEchoMode(QLineEdit.Password);self.art_key.setPlaceholderText('Use your own API key');l.addWidget(self.art_key);l.addWidget(label('Full-color heroes, covers and icons. Key stays in memory; cached images stay on this computer.','muted'));l.addWidget(button('Get SteamGridDB API key',self.open_art_site));l.addWidget(button('Save settings',self.save_settings,True));l.addWidget(button('Component notices',self.show_notices));l.addWidget(button('Check GitHub CLI login',lambda:self.task(lambda:gh('auth','status') or 'GitHub CLI authenticated')));l.addWidget(button('Open optional cloud builder',lambda:self.show_page('Builds')));l.addWidget(button('Advanced prepared Mac engine',lambda:self.show_page('Mac Games')));l.addWidget(label('GitHub is optional. Local Build never needs a repository or login.','muted'));l.addStretch()
    def make_appearance(self):
        l=self.page('Appearance');head=QHBoxLayout();head.addWidget(label('Appearance','heading'));head.addStretch();head.addWidget(button('Back to settings',lambda:self.show_page('Settings')));l.addLayout(head)
        l.addWidget(label('Personalize your workspace. Changes preview instantly and stay on this computer.','muted'))
        panel=QFrame();panel.setObjectName('panel');body=QVBoxLayout(panel);body.setContentsMargins(20,18,20,18);body.setSpacing(13)
        body.addWidget(label('Background themes','section'));self.theme_buttons={}
        for pair in (list(THEMES)[:3],list(THEMES)[3:]):
            row=QHBoxLayout()
            for name in pair:
                base,end,panel_color,field,fg,muted,accent,ink,border=THEMES[name]
                b=button(name,lambda _,name=name:self.choose_theme(name));b.setMinimumHeight(66);b.setCheckable(True)
                b.setStyleSheet(f'QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {base},stop:1 {end});color:{fg};border:1px solid {border};border-radius:12px;}} QPushButton:checked{{border:3px solid {accent};}}')
                row.addWidget(b,1);self.theme_buttons[name]=b
            body.addLayout(row)
        body.addWidget(label('Custom wallpaper','section'));self.background_toggle=QCheckBox('Use my background image');self.background_toggle.toggled.connect(self.toggle_wallpaper);body.addWidget(self.background_toggle)
        row=QHBoxLayout();row.addWidget(button('Choose Background',self.choose_background,True));row.addWidget(button('Remove Background',self.remove_background));row.addStretch();body.addLayout(row)
        self.wallpaper_status=label('','muted');body.addWidget(self.wallpaper_status)
        self.appearance_sliders={};self.slider_values={}
        for key,title,maximum in [('blur','Background blur',30),('brightness','Background brightness',100),('transparency','Panel transparency',30)]:
            row=QHBoxLayout();row.addWidget(label(title),2);slider=QSlider(Qt.Horizontal);slider.setRange(0,maximum);row.addWidget(slider,3);value=label('','muted');value.setMinimumWidth(44);row.addWidget(value);body.addLayout(row)
            self.appearance_sliders[key]=slider;self.slider_values[key]=value
            slider.valueChanged.connect(lambda v,key=key:self.appearance_value(key,v))
        l.addWidget(panel);row=QHBoxLayout();row.addWidget(button('Reset Appearance',self.reset_appearance));row.addStretch();row.addWidget(button('Done',lambda:self.show_page('Library'),True));l.addLayout(row);l.addStretch();self.sync_appearance_controls()
    def sync_appearance_controls(self):
        for name,b in self.theme_buttons.items():b.setChecked(name==self.appearance['theme'])
        self.background_toggle.blockSignals(True);self.background_toggle.setChecked(self.appearance['background']);self.background_toggle.blockSignals(False)
        self.wallpaper_status.setText('Custom image saved locally' if background_path(self.store.root).is_file() else 'No custom image selected · PNG, JPEG, WebP')
        for key,slider in self.appearance_sliders.items():
            slider.blockSignals(True);slider.setValue(self.appearance[key]);slider.blockSignals(False);self.slider_values[key].setText(str(self.appearance[key])+('' if key=='blur' else '%'))
    def apply_appearance(self,reload=False,save=False):
        self.appearance=normalize(self.appearance);QApplication.instance().setStyleSheet(stylesheet(self.appearance));self.backdrop.set_appearance(self.appearance,reload)
        if save:
            self.store.settings['appearance']=self.appearance.copy()
            try:self.store.save()
            except OSError as e:self.error(e)
    def change_appearance(self,**changes):
        self.appearance.update(changes);self.appearance=normalize(self.appearance);self.sync_appearance_controls();self.apply_appearance(save=True)
    def choose_theme(self,name):self.change_appearance(theme=name,background=False)
    def appearance_value(self,key,value):
        self.appearance[key]=value;self.slider_values[key].setText(str(value)+('' if key=='blur' else '%'));self.apply_appearance(save=True)
    def toggle_wallpaper(self,enabled):
        if enabled and not background_path(self.store.root).is_file():
            self.choose_background();self.sync_appearance_controls();return
        self.change_appearance(background=enabled)
    def choose_background(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose your background image','','Images (*.png *.jpg *.jpeg *.webp)')
        if not p:return
        try:import_background(self.store.root,p)
        except (OSError,ValueError) as e:self.error(e);return
        self.appearance['background']=True;self.sync_appearance_controls();self.apply_appearance(reload=True,save=True)
    def remove_background(self):
        try:background_path(self.store.root).unlink(missing_ok=True)
        except OSError as e:self.error(e);return
        self.appearance['background']=False;self.sync_appearance_controls();self.apply_appearance(reload=True,save=True)
    def reset_appearance(self):
        self.appearance=DEFAULT.copy();self.sync_appearance_controls();self.apply_appearance(reload=True,save=True)
    def open_art_site(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl('https://www.steamgriddb.com/profile/preferences'))
    def show_notices(self):
        path=Path(__file__).resolve().parent / "THIRD-PARTY-NOTICES.md"
        QMessageBox.information(self,"NXFusion · Component notices",path.read_text(encoding="utf-8"))
    def save_settings(self):self.store.settings['repo']=self.repo.text().strip();self.store.save();self.status.setText('Settings saved')

if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet(STYLE)
    if '--smoke' in sys.argv:
        from PySide6.QtCore import QTimer
        with tempfile.TemporaryDirectory() as tmp:
            window=Studio(Library(tmp));window.show()
            for page in window.pages:window.show_page(page);app.processEvents()
            QTimer.singleShot(100,app.quit);sys.exit(app.exec())
    window=Studio();window.show();sys.exit(app.exec())
