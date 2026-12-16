"""NXFusion Visual Studio: local library, appearance and independent Core tools."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser, simpledialog
from pathlib import Path
import json, os, sys, shutil, queue, uuid, re, threading, time, platform, random
from fusioncore import desktop, network_ui
from fusioncore.release import VERSION
from fusioncore.build import prepare, fork_build
from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageFont, ImageEnhance, ImageFilter
from analysis_studio import Studio as AnalysisStudio
from console_library import ConsoleLibrary, DesktopLibrary, ORDERS
from fusioncore.build_queue import BuildQueue, Selection
from fusioncore.artwork import inspect_art,store_icon

THEMES={
 'Midnight':('#111522','#191e2d','#252d40','#a9b8ff','#f1f3fa','#9ca8bf'),
 'Obsidian':('#121314','#202224','#303236','#e7d3a0','#f3f1eb','#a8a9af'),
 'Ocean':('#081d2b','#102f40','#184354','#65d6e8','#eafaff','#a1c2cf'),
 'Crimson':('#22121c','#311c2a','#472639','#ff91a9','#fff0f4','#d2a5b8'),
 'Forest':('#101e1a','#192e26','#294237','#b0e6a7','#f1f8ed','#a3c4ad'),
 'Frost':('#e8edf4','#ffffff','#d9e1ee','#375bd2','#15213b','#526480'),
 'Switch':('#171a20','#222730','#303846','#ff414f','#ffffff','#bac2d0'),
 'Switch 2':('#14171e','#21252e','#323845','#ff754d','#f7f9fd','#b2bbce'),
 'Re:Zero':('#121b32','#202c49','#344568','#95ccff','#f5f7ff','#bacdec'),
 'Anime Sakura':('#241523','#39273e','#50354c','#ffb1d8','#fff5fc','#dfbad6'),
 'Fusion Aurora':('#0a1326','#152438','#205066','#7ce6df','#f2f9ff','#a8c3d1'),
 'Anime Night':('#101126','#21223e','#32345b','#b3a1ff','#f4efff','#b6b3d7')}
DEFAULT={'theme':'Midnight','accent':'','wallpaper':'','dim':45,'blur':8,'games':[],'favorites':[],'console_expanded':True,'library_sort':'Built first','classic_layout':False,'desktop_view':'Grid'}
BASE=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'NXFusionVisualStudio'

def load_state(path):
    try:
        raw=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(raw,dict): raise ValueError()
    except (OSError,ValueError): raw={}
    s={**DEFAULT,**raw}
    if s['theme'] not in THEMES:s['theme']='Midnight'
    if not isinstance(s['games'],list):s['games']=[]
    if not isinstance(s['favorites'],list):s['favorites']=[]
    s['favorites']=[v for v in s['favorites'] if isinstance(v,str)]
    s['games']=[g for g in s['games'] if isinstance(g,dict) and all(isinstance(g.get(k),str) for k in ('id','name','title_id','version','module'))]
    if not isinstance(s['accent'],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',s['accent']):s['accent']=''
    if not isinstance(s['wallpaper'],str):s['wallpaper']=''
    for k,hi in [('dim',80),('blur',30)]:
        try:s[k]=max(0,min(hi,int(s[k])))
        except (TypeError,ValueError):s[k]=DEFAULT[k]
    if type(s.get('classic_layout')) is not bool:s['classic_layout']=False
    if s.get('desktop_view') not in ('Grid','List'):s['desktop_view']='Grid'
    if type(s['console_expanded']) is not bool:s['console_expanded']=True
    if s['library_sort'] not in ORDERS:s['library_sort']='Favorites first'
    return s

def save_state(path,state):
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2),encoding='utf-8');tmp.replace(path)

def asset_copy(src,base):
    with Image.open(src) as im:
        im.thumbnail((1920,1080)); im=ImageOps.exif_transpose(im).convert('RGB')
        dest=base/'art'/f'{uuid.uuid4().hex}.jpg';dest.parent.mkdir(parents=True,exist_ok=True);im.save(dest,quality=91)
    return str(dest)

def rgb(x):return tuple(int(x[i:i+2],16) for i in (1,3,5))
def contrast(x):return '#111522' if sum(a*b for a,b in zip(rgb(x),(0.299,0.587,0.114)))>145 else '#ffffff'

def placeholder(name,size,accent,bg):
    w,h=size; c=rgb(accent); b=rgb(bg); im=Image.new('RGB',size); d=ImageDraw.Draw(im)
    for y in range(h):
        f=.08+.40*(1-y/max(1,h)); d.line((0,y,w,y),fill=tuple(int(a*(1-f)+z*f) for a,z in zip(b,c)))
    for i in range(4):
        q=int(w*(.28+i*.16));d.ellipse((w*.50-q,h*.38-q,w*.50+q,h*.38+q),outline=tuple(int(a*.50+z*.50) for a,z in zip(b,c)),width=2)
    initials=''.join(x[0].upper() for x in name.split()[:3]) or 'NX'
    try:font=ImageFont.truetype('DejaVuSans-Bold.ttf',max(7,int(w*.21)))
    except OSError:font=ImageFont.load_default()
    d.text((w*.5,h*.38),initials,font=font,fill='white',anchor='mm')
    return im

def art_image(path,name,size,accent,bg):
    if not path:return placeholder(name,size,accent,bg)
    try:
        with Image.open(path) as im:return ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),size,method=Image.Resampling.LANCZOS)
    except (OSError,TypeError,ValueError):return placeholder(name,size,accent,bg)


def theme_art(theme,size,accent=None):
    """Original abstract theme artwork: no third-party logos, character images or downloads."""
    w,h=map(lambda n:max(1,int(n)),size); c=THEMES[theme]; accent=accent or c[3]
    a,b=rgb(accent),rgb(c[0]); im=Image.new('RGB',(w,h));d=ImageDraw.Draw(im)
    for x in range(w):
        t=.05+.42*(x/max(1,w-1));d.line((x,0,x,h),fill=tuple(round(v*(1-t)+u*t) for v,u in zip(b,a)))
    layer=Image.new('RGBA',(w,h));d=ImageDraw.Draw(layer); scale=max(1,h/180)
    if theme in ('Switch','Switch 2'):
        colors=('#18bde3','#f83b51') if theme=='Switch' else ('#81c4e9','#ff754d')
        for j,col in enumerate(colors):
            x=w*(.60+.23*j);y=h*.52;ww=h*.30;hh=h*.75
            d.rounded_rectangle((x-ww/2,y-hh/2,x+ww/2,y+hh/2),radius=max(2,int(ww*.35)),fill=(*rgb(col),185))
            d.ellipse((x-ww*.22,y-hh*.26,x+ww*.22,y-hh*.26+ww*.44),fill=(12,18,28,210))
            for k in (-1,1):d.ellipse((x+k*ww*.14-ww*.06,y+hh*.15-ww*.06,x+k*ww*.14+ww*.06,y+hh*.15+ww*.06),fill=(245,249,255,190))
        for i in range(5):d.line((w*.48+i*12*scale,h,w*.77+i*12*scale,0),fill=(255,255,255,32),width=max(1,int(scale*2)))
    elif theme in ('Re:Zero','Anime Sakura','Anime Night'):
        rng=random.Random(193+len(theme)); col=rgb(accent)
        if theme=='Re:Zero':
            for i in range(8):
                x=w*(.55+i*.059);y=h*(.16+.68*(i%3)/2);r=h*(.16+.035*(i%3));d.polygon([(x,y-r),(x+r*.55,y),(x,y+r),(x-r*.55,y)],fill=(*col,34),outline=(*col,140),width=max(1,int(scale)))
                d.line((x-r*.55,y,x+r*.55,y),fill=(*col,100),width=1)
        elif theme=='Anime Night':
            x,y,r=w*.78,h*.34,h*.23;d.ellipse((x-r,y-r,x+r,y+r),fill=(224,218,255,185));d.ellipse((x-r*.2,y-r*1.22,x+r*1.7,y+r*.6),fill=(*rgb(c[0]),220))
        for i in range(55):
            x=rng.uniform(w*.33,w);y=rng.uniform(0,h);r=rng.uniform(1,6)*scale
            if theme=='Anime Sakura':d.ellipse((x-r*1.7,y-r*.6,x+r*1.7,y+r*.6),fill=(*col,rng.randint(60,200)))
            else:d.line((x-r,y,x+r,y),fill=(*col,160),width=1);d.line((x,y-r,x,y+r),fill=(*col,160),width=1)
    else:
        for i in range(6):
            r=h*(.2+i*.15);x=w*.78;y=h*.45;d.ellipse((x-r,y-r,x+r,y+r),outline=(*rgb(accent),55),width=max(1,int(scale*2)))
    return Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB')

class Studio(AnalysisStudio):
    def __init__(self,base=BASE):
        # A previous workspace may still be referenced by a cycle of callbacks.
        # Finalize abandoned Tcl interpreters here before starting any workers.
        import gc
        gc.collect()
        tk.Tk.__init__(self);self.base=Path(base);self.path=self.base/'library.json';self.data=load_state(self.path)
        self.title(f'NXFusion Studio {VERSION}');self.geometry('1200x820');self.minsize(900,650)
        try:
            self.app_icon=ImageTk.PhotoImage(Image.open(Path(__file__).resolve().parent/'assets'/'nxfusion.png'));self.iconphoto(True,self.app_icon)
        except OSError:pass
        self.companion=None;self.online_result=tk.StringVar()
        self.events=queue.Queue();self.running=False;self.queue_active=False;self.last_output=None;self.status=tk.StringVar(value='Ready');self.stage=tk.StringVar(value='Awaiting game input')
        self.build_percent=tk.DoubleVar(value=0)
        self.queue_error = None
        try:
            self.build_queue = BuildQueue(self.base/'build-queue')
        except (ValueError, RuntimeError, OSError) as exc:
            self.build_queue = BuildQueue()
            self.queue_error = str(exc)
        self.vars={k:tk.StringVar(value=v) for k,v in [('Executable',''),('Title ID',''),('Game name',''),('Update version','Auto'),('Output directory',str(Path.home()/'Downloads'/'NXFusion-Profiles'))]}
        # One executor for the entire window. Page switches only cancel queued art.
        self.art_loader=desktop.art_loader()
        self.selected=None;self.page='Home';self.photos=[];self.fav_only=False;self.fullscreen=False;self.library_view=None;self.search=tk.StringVar()
        self.search_trace=self.search.trace_add('write',lambda *_:self.refresh_cards() if self.page in ('Library','Console') else None)
        self.shell=tk.Frame(self);self.shell.pack(fill='both',expand=True)
        self.sidebar=tk.Frame(self.shell,width=192);self.sidebar.pack(side='left',fill='y');self.sidebar.pack_propagate(False)
        self.main=tk.Frame(self.shell);self.main.pack(side='left',fill='both',expand=True)
        self.content=tk.Frame(self.main);self.content.pack(fill='both',expand=True)
        # Keep the console alive while switching pages.
        self.console=tk.Frame(self.main);self.console.pack(fill='x',side='bottom');self.console.pack_propagate(False);self.console.configure(height=180);self.content.pack_forget();self.content.pack(fill='both',expand=True)
        bar=tk.Frame(self.console);bar.pack(fill='x',padx=14,pady=5);self.console_bar=bar
        self.console_title=tk.Label(bar,text='LIVE CONSOLE',font=('Segoe UI',10,'bold'));self.console_title.pack(side='left');self.console_status=tk.Label(bar,textvariable=self.status);self.console_status.pack(side='right',padx=8)
        self.console_toggle=self.button(bar,'Collapse',self.toggle_console);self.console_toggle.pack(side='right',padx=5)
        self.button(bar,'Save',self.save_log).pack(side='right');self.button(bar,'Clear',self.clear_log).pack(side='right',padx=5)
        self.log=tk.Text(self.console,height=6,bg='#10121a',fg='#d6deeb',font=('Consolas',10),relief='flat',wrap='word',padx=12,pady=6,state='disabled');self.log.pack(fill='both',expand=True,padx=12,pady=(0,10));self.log.tag_configure('ok',foreground='#9ae6b4');self.log.tag_configure('error',foreground='#ff9b9b');self.log.tag_configure('info',foreground='#b7c6ff')
        self.style=ttk.Style(self);self.style.theme_use('clam');self.progress=ttk.Progressbar(bar,mode='indeterminate',length=90);self.progress.pack(side='right',padx=8)
        self.topbar=None
        modifier='Command' if sys.platform=='darwin' else 'Control'
        self.bind(f'<{modifier}-f>',self.find_game)
        self.bind(f'<{modifier}-o>',lambda _:self.import_game())
        self.apply_theme();self.set_console(self.data['console_expanded']);self.show('Library');self.bind('<F11>',lambda _:self.toggle_fullscreen());self.bind('<Escape>',lambda _:self.exit_fullscreen());self.write(f'NXFusion Studio {VERSION} initialized. Library artwork and appearance are stored locally.','ok');self.write('Choose Builds to create a package or open Advanced tools for independent analysis.','info');self.poll_id=self.after(100,self.poll);self.protocol('WM_DELETE_WINDOW',self.close);self.bind_all('<MouseWheel>',self.scroll_wheel,add='+');self.bind_all('<Button-4>',self.scroll_wheel,add='+');self.bind_all('<Button-5>',self.scroll_wheel,add='+')
        if self.queue_error:
            self.write('Queue unavailable. '+self.queue_error, 'error')
        elif self.build_queue.pending or self.build_queue.failed:
            self.write('Saved builds restored and paused. Review them in Queue.', 'info')
    def colors(self):return self.palette
    def apply_theme(self):
        self.palette=list(THEMES[self.data['theme']]);self.palette[3]=self.data['accent'] or self.palette[3]
        bg,panel,field,accent,fg,muted=self.palette
        for w in (self,self.shell,self.main,self.content):w.configure(bg=bg)
        for w in (self.sidebar,self.console,self.console_bar):w.configure(bg=panel)
        self.console_title.configure(bg=panel,fg=fg);self.console_status.configure(bg=panel,fg=muted)
        self.style.configure('TProgressbar',background=accent,troughcolor=field)
        for w in self.console_bar.winfo_children():
            if isinstance(w,tk.Button):w.configure(bg=field,fg=fg,activebackground=accent,activeforeground=contrast(accent))
        self.draw_nav()
    def button(self,parent,label,command,primary=False):
        bg,panel,field,accent,fg,muted=getattr(self,'palette',THEMES['Midnight']);return tk.Button(parent,text=label,command=command,bg=accent if primary else field,fg=contrast(accent) if primary else fg,activebackground=accent,activeforeground=contrast(accent),font=('Segoe UI',10,'bold'),relief='flat',borderwidth=0,highlightthickness=1,highlightbackground=panel,highlightcolor=accent,padx=12,pady=7,cursor='hand2')
    def label(self,p,text,sz=11,muted=False,bold=False,bg=None,**kw):
        return tk.Label(p,text=text,bg=bg or self.palette[0],fg=self.palette[5 if muted else 4],font=('Segoe UI',sz,'bold' if bold else 'normal'),**kw)
    def draw_nav(self):
        if not self.data['classic_layout']:return
        for w in self.sidebar.winfo_children():w.destroy()
        bg,panel,field,accent,fg,muted=self.palette
        self.label(self.sidebar,'NXFUSION',22,bold=True,bg=panel).pack(anchor='w',padx=18,pady=(25,0));self.label(self.sidebar,'V I S U A L  S T U D I O',8,True,bg=panel).pack(anchor='w',padx=18,pady=(2,28))
        self.label(self.sidebar,'WORKSPACE',9,True,bg=panel).pack(anchor='w',padx=18,pady=(0,6))
        for icon,name in [('⌂','Home'),('▦','Library'),('⌘','Build'),('▤','Queue'),('▤','History'),('▣','Console'),('↔','Network'),('≡','Diagnostics'),('◈','Appearance')]:
            b=self.button(self.sidebar,f'{icon}   {name}',lambda n=name:self.show(n),self.page==name);b.configure(anchor='w');b.pack(fill='x',padx=12,pady=4)
        self.button(self.sidebar,'New layout',self.toggle_layout).pack(side='bottom',fill='x',padx=12,pady=10)
    def toggle_layout(self):
        self.data['classic_layout']=not self.data['classic_layout']
        self.persist()
        self.show('Library')
    def find_game(self,event=None):
        if self.data['classic_layout'] or self.grab_current() is not None:return
        if self.page!='Library':self.show('Library')
        entry=self.library_view.search
        if entry is None:return 'break'
        entry.focus_set()
        entry.select_range(0,'end')
        return 'break'
    def scroll_wheel(self,event):
        w=event.widget
        if isinstance(w,(tk.Text,tk.Entry,ttk.Combobox,tk.Scale)):return
        while w is not None and w is not self.content:w=getattr(w,'master',None)
        if w is None:return
        if self.page=='Console':
            if self.library_view and w is not None:
                direction=-1 if getattr(event,'num',None)==4 or getattr(event,'delta',0)>0 else 1
                return self.library_view.move(direction)
            return
        canvas=self.library_view.canvas if self.page=='Library' and self.library_view else getattr(self,'scroll_canvas',None)
        if canvas is None or not canvas.winfo_exists():return
        n=getattr(event,'num',None);delta=getattr(event,'delta',0)
        direction=-1 if n==4 or delta>0 else 1 if n==5 or delta<0 else 0
        if direction:
            amount=3
            if isinstance(self.library_view,desktop.Library):
                amount=min(120,max(1,abs(delta)*5)) if sys.platform=='darwin' else 56
            canvas.yview_scroll(direction*amount,'units')
            return 'break'
    def set_console(self,expanded):
        self.console.configure(height=180 if expanded else 48)
        if expanded:self.log.pack(fill='both',expand=True,padx=12,pady=(0,10))
        else:self.log.pack_forget()
        self.console_toggle.configure(text='Collapse' if expanded else 'Expand')
    def toggle_console(self):
        self.data['console_expanded']=not self.data['console_expanded'];self.set_console(self.data['console_expanded']);self.persist()
    def persist(self):save_state(self.path,self.data)
    def show(self,page):
        self.page=page;self.draw_nav()
        if self.library_view is not None:
            if self.library_view.pending is not None and self.library_view.canvas.winfo_exists():self.library_view.canvas.after_cancel(self.library_view.pending)
            self.library_view=None
        classic=self.data['classic_layout']
        if self.topbar is not None:
            self.topbar.destroy()
            self.topbar=None
        if page=='Console' or not classic:
            self.sidebar.pack_forget()
        elif not self.sidebar.winfo_manager():
            self.sidebar.pack(side='left',fill='y',before=self.main)
        if page=='Console' or (page=='Library' and not classic):
            self.console.pack_forget()
        elif not self.console.winfo_manager():
            self.console.pack(side='bottom',fill='x',before=self.content)
        if not classic and page!='Console':
            self.topbar=tk.Frame(self.main)
            self.topbar.pack(side='top',fill='x',before=self.content)
            desktop.navigation(self,self.topbar)
        for w in self.content.winfo_children():w.destroy()
        self.photos=[];self.content.configure(bg=self.palette[0])
        if page in ('Home','Build','Advanced','Queue','History','Network','Diagnostics'):
            outer=self.content;canvas=tk.Canvas(outer,bg=self.palette[0],highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
            sb=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);sb.pack(side='right',fill='y');canvas.configure(yscrollcommand=sb.set)
            body=tk.Frame(canvas,bg=self.palette[0]);item=canvas.create_window((0,0),window=body,anchor='nw')
            body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
            canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
            self.content=body
            try:getattr(self,'page_'+page.lower())()
            finally:self.content=outer
            self.scroll_canvas=canvas
        else:
            self.scroll_canvas=None;getattr(self,'page_'+page.lower())()
    def page_home(self):
        self.header('Welcome to NXFusion',f'Studio {VERSION}  •  Registered profiles')
        bg,panel,field,accent,fg,muted=self.palette
        hero=tk.Canvas(self.content,height=160,bg=panel,highlightthickness=0);hero.pack(fill='x',padx=25,pady=(0,14))
        def paint(e):
            im=theme_art(self.data['theme'],(max(1,e.width),max(1,e.height)),accent)
            if self.data['theme']=='Frost':im=Image.blend(im,Image.new('RGB',im.size,(15,23,42)),.65)
            self.home_photo=ImageTk.PhotoImage(im);hero.delete('all');hero.create_image(0,0,image=self.home_photo,anchor='nw')
            hero.create_text(22,22,anchor='nw',text='NXFUSION   /   CORE STUDIO',fill='white',font=('Segoe UI',10,'bold'))
            hero.create_text(22,48,anchor='nw',text='Build. Test. Create.',fill='white',font=('Segoe UI',29,'bold'))
            hero.create_text(24,112,anchor='nw',text='Independent Core  •  Native texture tools',fill='white',font=('Segoe UI',11))
        hero.bind('<Configure>',paint)
        strip=tk.Frame(self.content,bg=bg);strip.pack(fill='x',padx=25,pady=(0,14))
        for i,(value,label) in enumerate(((str(len(self.data['games'])),'Library entries'),(str(len(set(self.data['favorites']) & {g['id'] for g in self.data['games']})),'Favorites'),('Local','Build workflow'))):
            card=tk.Frame(strip,bg=panel,padx=14,pady=13);card.grid(row=0,column=i,sticky='nsew',padx=(0,8));strip.columnconfigure(i,weight=1,uniform='metric');self.label(card,value,20,bold=True,bg=panel).pack(anchor='w');self.label(card,label,10,True,bg=panel).pack(anchor='w')
        f=tk.Frame(self.content,bg=panel,padx=16,pady=12);f.pack(fill='x',padx=25,pady=(0,12));self.label(f,'QUICK ACTIONS',10,bold=True,bg=panel).pack(anchor='w',pady=(0,8));r=tk.Frame(f,bg=panel);r.pack(fill='x');self.button(r,'Import game',self.import_game,True).pack(side='left');self.button(r,'Build studio',lambda:self.show('Build')).pack(side='left',padx=6);self.button(r,'Build history',lambda:self.show('History')).pack(side='left')
        self.label(self.content,'Release status: CPU texture tools tested. Game builds and GPU acceleration require device verification.',10,True,wraplength=690,justify='left').pack(anchor='w',padx=25,pady=(0,12))
    def queue_problem(self, error):
        self.queue_active=False
        self.write('Queue paused. '+str(error), 'error')
        messagebox.showerror('Build queue', str(error))

    def submit_build(self, label, work, enqueue=False, *, args=None, backend=None, target=None):
        if not enqueue:
            self.run(label,work)
            return
        if self.queue_error:
            return self.queue_problem(self.queue_error)
        source,title,version,out=args
        try:
            selection=Selection(os.path.abspath(source),title,version,os.path.abspath(out),backend,target)
            self.build_queue.add(label, work, selection)
        except (ValueError, OSError) as e:
            return self.queue_problem(e)
        self.write('Queued: '+label,'info')
        self.show('Queue')

    def restore_work(self, selection):
        from fusioncore.next_windows import package_input
        if selection.backend=='windows':
            if sys.platform!='win32':
                raise ValueError('This queued job requires Windows.')
        else:
            from fusioncore.mac077 import require_mac
            require_mac()
        source=selection.source
        if not messagebox.askyesno('Review saved build',
                f'{selection.label}\nGame: {source}\nTitle ID: {selection.title or "Auto"}\n'
                f'Output: {selection.output}\n\nRestart using the current pinned builder? '
                'Studio rechecks inputs and tools. Auto selects from the current game files.'):
            return None
        if not Path(source).exists():
            raise ValueError('Game input is missing. Reconnect the drive or replace this job.')
        keys=None
        if package_input(source):
            keys=filedialog.askopenfilename(title='Select authorized local key file')
            if not keys:
                return None
        matches=[g['id'] for g in self.data['games'] if g['module']==source]
        args=(source,selection.title,selection.version,selection.output)
        return self.build_work(selection.backend, selection.target, args, keys,
                               matches[0] if len(matches)==1 else None)

    def build_work(self, backend, target, args, keys, game_id):
        def work():
            log=lambda line:self.events.put(('line',line))
            if backend=='windows':
                from fusioncore.next_windows import build
                job=build(self.base,*args,chip=target,keys=keys,log=log)
                artifact=Path(job)/'game.ipa'
                message='IPA structure verified; sign and test on your device.'
            else:
                from fusioncore.mac077 import build
                job=build(self.base,*args,target=target,keys=keys,log=log)
                artifact=Path(job)/('game.ipa' if target=='ios' else 'game.app')
                message='Package structure verified; device or Mac gameplay test required.'
            if game_id and artifact.exists():
                self.events.put(('artifact',(game_id,str(artifact))))
            return message,str(job)
        return work

    def page_queue(self):
        self.header('Build queue','Sequential local builds · explicit start · pauses on failure')
        bg,panel,field,accent,fg,muted=self.palette
        if self.queue_error:
            self.label(self.content,'Queue unavailable. '+self.queue_error,11,True,wraplength=650).pack(anchor='w',padx=25)
            return
        bar=tk.Frame(self.content,bg=panel,padx=14,pady=12);bar.pack(fill='x',padx=25,pady=(0,12))
        self.button(bar,'Start / resume',self.start_queue,True).pack(side='left')
        self.button(bar,'Pause after current',self.pause_queue).pack(side='left',padx=6)
        self.button(bar,'Retry failed',self.retry_queue).pack(side='left',padx=4)
        self.button(bar,'Add a build',lambda:self.show('Build')).pack(side='right')
        self.label(self.content,'Studio saves input and output paths, title ID, update and target locally. Restored builds wait for your review and a fresh key selection when required.',10,True,wraplength=650,justify='left').pack(anchor='w',padx=25,pady=(0,8))
        if self.build_queue.failed:
            self.label(self.content,'Available to retry · '+self.build_queue.failed.label,11,True,wraplength=650).pack(anchor='w',padx=25,pady=5)
        if self.build_queue.active:
            self.label(self.content,'Running: '+self.build_queue.active.label,12,bold=True).pack(anchor='w',padx=25,pady=8)
            tk.Label(self.content,textvariable=self.stage,bg=bg,fg=muted,wraplength=650,justify='left').pack(anchor='w',padx=25,pady=(0,8))
        for i,item in enumerate(self.build_queue.pending):
            row=tk.Frame(self.content,bg=panel,padx=14,pady=9);row.pack(fill='x',padx=25,pady=3)
            self.label(row,str(i+1)+'  ·  '+item.label,11,bold=True,bg=panel,wraplength=420,justify='left').pack(side='left')
            self.button(row,'Remove',lambda i=i:self.edit_queue(i,0)).pack(side='right')
            self.button(row,'Down',lambda i=i:self.edit_queue(i,1)).pack(side='right',padx=3)
            self.button(row,'Up',lambda i=i:self.edit_queue(i,-1)).pack(side='right')
        for label,status in reversed(self.build_queue.history):
            self.label(self.content,status+'  ·  '+label,10,True,wraplength=650,justify='left').pack(anchor='w',padx=25,pady=3)
        if not self.build_queue.pending and not self.build_queue.active:
            self.label(self.content,'No pending builds. Import a game and choose Add to queue in Build.',11,True,wraplength=650).pack(anchor='w',padx=25,pady=12)
    def edit_queue(self,index,delta):
        try:
            if delta:self.build_queue.move(index,delta)
            else:self.build_queue.remove(index)
        except (OSError, ValueError) as e:
            return self.queue_problem(e)
        self.show('Queue')
    def retry_queue(self):
        if self.running:return
        try:
            if not self.build_queue.retry_failed():
                return messagebox.showinfo('Build queue','Check for a failed job and free queue space.')
        except (OSError, ValueError) as e:
            return self.queue_problem(e)
        self.show('Queue')
    def pause_queue(self):
        self.queue_active=False;self.write('Queue paused; any running build continues.','info')
    def start_queue(self):
        if self.running:
            messagebox.showinfo('Build queue','A job is running. Resume after it finishes.');return
        self.queue_active=True;self.advance_queue()
    def advance_queue(self):
        if not self.queue_active or self.running:return
        if not self.build_queue.pending:
            self.queue_active=False
            return
        item=self.build_queue.pending[0]
        try:
            work=item.work or self.restore_work(item.selection)
            if not work or self.running or not self.queue_active:
                self.queue_active=False
                return
            if not self.build_queue.pending or self.build_queue.pending[0] is not item:
                raise ValueError('Queue changed during review. Resume to check again.')
            self.build_queue.take()
        except (OSError, ValueError, RuntimeError) as e:
            return self.queue_problem(e)
        self.run(item.label,work)
        if self.page=='Queue':self.show('Queue')
    def page_history(self):
        from fusioncore.history import recent_jobs
        self.header('Build history','Local build reports • package checks are not gameplay checks.')
        bg,panel,field,accent,fg,muted=self.palette
        bar=tk.Frame(self.content,bg=bg);bar.pack(fill='x',padx=25,pady=(0,12));self.label(bar,self.vars['Output directory'].get(),10,True,wraplength=580,justify='left').pack(side='left');self.button(bar,'Refresh',lambda:self.show('History')).pack(side='right')
        try:jobs=recent_jobs(self.vars['Output directory'].get())
        except OSError:jobs=[]
        if not jobs:self.label(self.content,'No local build reports found. Choose an output folder in Build and compile a game.',12,True,wraplength=680,justify='left').pack(anchor='w',padx=25,pady=12)
        for job in jobs:
            f=tk.Frame(self.content,bg=panel,padx=14,pady=12);f.pack(fill='x',padx=25,pady=(0,8));r=tk.Frame(f,bg=panel);r.pack(fill='x');self.label(r,job['title_id']+'  •  '+job['version'],13,bold=True,bg=panel).pack(side='left');self.button(r,'Open folder',lambda j=job:self.open_job(j['folder'])).pack(side='right');self.label(f,{'started':'Interrupted or running','failed':'Build failed','ipa_structurally_valid':'IPA structure verified — gameplay untested','app_structurally_valid':'Mac app structure verified — gameplay untested'}[job['status']],10,True,bg=panel).pack(anchor='w');
            if job['error']:self.label(f,job['error'],10,True,bg=panel,wraplength=670,justify='left').pack(anchor='w',pady=(4,0))
    def open_job(self,path):
        self.last_output=path;self.open_output()
    def header(self,title,sub):
        row=tk.Frame(self.content,bg=self.palette[0]);row.pack(fill='x',padx=25,pady=(20,12));self.label(row,title,24,bold=True).pack(anchor='w');self.label(row,sub,10,True).pack(anchor='w',pady=(3,0));return row
    def page_library(self):
        view=DesktopLibrary if self.data['classic_layout'] else desktop.Library
        self.library_view=view(self,self.content)
    def page_console(self):
        self.library_view=ConsoleLibrary(self,self.content)
    def toggle_fullscreen(self):
        self.fullscreen=not self.fullscreen;self.attributes('-fullscreen',self.fullscreen)
    def exit_fullscreen(self):
        if self.fullscreen:self.fullscreen=False;self.attributes('-fullscreen',False)
    def refresh_cards(self):
        if self.library_view is not None and self.library_view.canvas.winfo_exists():self.library_view.refresh()
    def toggle_favorite(self,gid):
        f=self.data['favorites'];self.data['favorites']=[x for x in f if x!=gid] if gid in f else f+[gid];self.persist();self.refresh_cards()
    def page_network(self):
        network_ui.network_page(self)
    def set_selected(self,g):
        self.selected=g['id'];self.vars['Executable'].set(g['module']);self.vars['Title ID'].set(g['title_id']);self.vars['Game name'].set(g['name']);self.vars['Update version'].set(g.get('version') or 'Auto')
    def install_signed_ios(self):
        if self.running:return
        if sys.platform!='darwin':return messagebox.showinfo('Device installation','This route requires Xcode on a Mac.')
        app=filedialog.askdirectory(title='Choose your signed iOS .app bundle',mustexist=True)
        if not app:return
        device=simpledialog.askstring('Connected device','Enter the paired device identifier from Xcode Device Hub / Devices and Simulators.',parent=self)
        if not device:return
        if not messagebox.askyesno('Install app','Install the selected signed app on this device? An existing app with the same bundle identifier may be updated. No signing or provisioning changes are made.'):return
        from fusioncore.device_install import install
        def work():
            result=install(app,device,log=lambda line:self.events.put(('line',line)))
            return ('Apple device tool reported installation success. Gameplay not verified.',str(Path(app).parent))
        self.run('Installing signed iOS app',work)
    def export_phone(self,g):
        if self.running:return
        artifact=Path(g.get('artifact',''))
        if not artifact.is_file() or artifact.suffix.lower()!='.ipa':
            return messagebox.showinfo('iPhone export','Build an iPhone IPA first.')
        out=filedialog.askdirectory(title='Export verified IPA for your iPhone')
        if not out:return
        from fusioncore.phone_export import export
        def work():
            folder=export(artifact,out,log=lambda line:self.events.put(('line',line)))
            return ('IPA exported with integrity manifest. Sign/install separately; shared-shell import is not supported.',str(folder))
        self.run('Preparing iPhone transfer package',work)
    def open_artifact(self,g):
        p=Path(g.get('artifact',''))
        if not g.get('artifact') or not p.exists():return messagebox.showinfo('Output','No existing build is linked to this game.')
        if sys.platform=='darwin' and p.suffix.lower()=='.app':
            import subprocess
            subprocess.Popen(['open',str(p)])
        else:self.open_job(str(p.parent))
    def select(self,g,open_build=False):
        self.set_selected(g);self.refresh_cards()
        if open_build:self.show('Build')
    def import_game(self):self.edit_game(None)
    def edit_game(self,g):
        if self.running:messagebox.showinfo('Busy','Finish the current analysis first.');return
        old=g or {}
        w=tk.Toplevel(self)
        w.title('Game details' if g else 'Add a game')
        w.transient(self)
        w.grab_set()
        w.configure(bg=self.palette[0])
        w.bind('<Escape>',lambda event:w.destroy())
        fields={k:tk.StringVar(value=old.get(k,v)) for k,v in [
            ('name',''),('module',''),('title_id',''),('version','Auto'),('platform','Switch / Switch 2'),
            ('cover',''),('icon',''),('backdrop',''),('artifact','')]}
        if not self.data['classic_layout']:
            heading=tk.Frame(w,bg=self.palette[0])
            heading.pack(fill='x',padx=18,pady=(18,10))
            self.label(heading,'Game details' if g else 'Add a game',17,bold=True).pack(side='left')
            self.label(heading,'NXFusion',11,True).pack(side='right')
        extra=None
        for k,title in [('name','Game name'),('module','Game file / ExeFS main'),('title_id','Title ID (optional)'),('version','Update (Auto or vN)'),('platform','Platform'),('cover','Cover artwork'),('icon','Game icon'),('backdrop','Wide game backdrop'),('artifact','Existing .ipa / .app')]:
            if k=='title_id' and not self.data['classic_layout']:
                extra=tk.Frame(w,bg=self.palette[0])
            parent=w if extra is None or k=='artifact' else extra
            r=tk.Frame(parent,bg=self.palette[0])
            r.pack(fill='x',padx=18,pady=4)
            self.label(r,title,10,True,width=20,anchor='w').pack(side='left')
            tk.Entry(r,textvariable=fields[k],bg=self.palette[2],fg=self.palette[4],width=32,
                     insertbackground=self.palette[4],relief='flat').pack(side='left',fill='x',expand=True,ipady=6)
            if k in ('module','cover','icon','backdrop','artifact'):
                def pick(k=k):
                    p=filedialog.askopenfilename(parent=w,filetypes=[('Images','*.png *.jpg *.jpeg *.webp')] if k not in ('module','artifact') else [('All files','*')]);
                    if p:fields[k].set(p)
                    if p and k in ('module','artifact') and not fields['name'].get():fields['name'].set(inspect_art(p)['name'] if k=='artifact' else (Path(p).stem if Path(p).name!='main' else Path(p).parent.parent.name))
                self.button(r,'Browse',pick).pack(side='left',padx=5)
                if k in ('module','artifact'):
                    def folder(k=k):
                        p=filedialog.askdirectory(parent=w);
                        if p:fields[k].set(p);fields['name'].set(fields['name'].get() or Path(p).stem)
                    self.button(r,'Folder',folder).pack(side='left')
        def save():
            d={k:v.get().strip() for k,v in fields.items()}
            if not d['name'] and (d['module'] or d['artifact']):d['name']=inspect_art(d['artifact'] or d['module'])['name']
            if not d['name'] or not (d['module'] or d['artifact']) or (d['module'] and not Path(d['module']).exists()) or (d['artifact'] and not (Path(d['artifact']).exists() and Path(d['artifact']).suffix.lower() in ('.ipa','.app'))) or (d['title_id'] and not re.fullmatch(r'[0-9A-Fa-f]{16}',d['title_id'])) or (d['version'].lower() not in ('','auto') and not re.fullmatch(r'v\d+',d['version'])):messagebox.showerror('Check inputs','Enter a name, an existing game source or built .ipa/.app, optional 16-digit title ID and Auto or v<number> version.',parent=w);return
            try:
                for k in ('cover','icon','backdrop'):
                    if d[k] and d[k]!=old.get(k):d[k]=asset_copy(d[k],self.base)
                if not d['icon']:
                    for src in (d['module'],d['artifact']):
                        if src:
                            found=inspect_art(src);d['icon']=store_icon(found['icon'],self.base)
                            if d['icon']:break
                d['id']=old.get('id',uuid.uuid4().hex);d['title_id']=d['title_id'].upper()
                if not g:
                    self.desktop_filter=desktop.FILTERS[0]
                    self.search.set('')
                self.data['games']=[x for x in self.data['games'] if x['id']!=d['id']]+[d];self.persist();w.destroy();self.show('Library');self.select(d);self.write('Library entry saved: '+d['name'],'ok')
            except Exception as e:messagebox.showerror('Import failed',str(e),parent=w)
        def detect():
            try:
                for src in (fields['module'].get(),fields['artifact'].get()):
                    if not src:continue
                    found=inspect_art(src)
                    if not fields['name'].get():fields['name'].set(found['name'])
                    if found['icon']:
                        fields['icon'].set(store_icon(found['icon'],self.base));messagebox.showinfo('Artwork','Local game icon found.',parent=w);return
                messagebox.showinfo('Artwork','No standalone icon found. Compiled asset catalogs and encrypted packages are not decoded by the artwork browser.',parent=w)
            except Exception as e:messagebox.showerror('Artwork',str(e),parent=w)
        if not self.data['classic_layout']:
            def toggle():
                if extra.winfo_manager():
                    extra.pack_forget()
                    details.configure(text='+  Artwork and game settings')
                else:
                    extra.pack(fill='x',before=actions)
                    details.configure(text='−  Artwork and game settings')
            details=self.button(w,'+  Artwork and game settings',toggle)
            details.pack(anchor='w',padx=18,pady=8)
        w.minsize(710,0)
        w.resizable(True,False)
        actions=tk.Frame(w,bg=self.palette[0]);actions.pack(fill='x',padx=18,pady=12);self.button(actions,'Save game',save,True).pack(side='right');self.button(actions,'Detect local icon',detect).pack(side='right',padx=6)
        if g and not self.data['classic_layout']:toggle()
        self.button(actions,'Cancel',w.destroy).pack(side='right')
        if g:
            def remove():
                if messagebox.askyesno('Remove entry','Remove from library? Original game files remain untouched.',parent=w):self.data['games']=[x for x in self.data['games'] if x['id']!=g['id']];self.data['favorites']=[x for x in self.data['favorites'] if x!=g['id']];self.selected=None;self.persist();w.destroy();self.show('Library')
            self.button(actions,'Remove',remove).pack(side='left')
    def page_build(self):
        if self.data['classic_layout']:return self.page_advanced()
        desktop.build_page(self,self.content)
    def page_advanced(self):
        self.header('Build studio','Local IPA builder · Registered games and updates' if sys.platform!='darwin' else 'Apple Silicon · Registered games and updates')
        f=tk.Frame(self.content,bg=self.palette[1],padx=16,pady=12);f.pack(fill='x',padx=25);self.label(f,'GAME INPUT',11,bold=True,bg=self.palette[1]).pack(anchor='w',pady=(0,5))
        def field(parent,k,label):
            r=tk.Frame(parent,bg=self.palette[1]);r.pack(fill='x',pady=3);self.label(r,label,10,True,bg=self.palette[1],width=19,anchor='w').pack(side='left');tk.Entry(r,textvariable=self.vars[k],bg=self.palette[2],fg=self.palette[4],insertbackground=self.palette[4],relief='flat').pack(side='left',fill='x',expand=True,ipady=5)
            if k in ('Executable','Output directory'):self.button(r,'Browse',lambda k=k:self.pick(k)).pack(side='left',padx=5)
            if k=='Executable':self.button(r,'Folder',self.pick_source_folder).pack(side='left')
        field(f,'Executable','Game file / folder');field(f,'Output directory','Save package to' if sys.platform=='darwin' else 'Save IPA to')
        self.label(f,'Title ID and update are detected from your game. The registered profile decides the automatic update.',10,True,bg=self.palette[1],wraplength=680,justify='left').pack(anchor='w',pady=5)
        advanced=tk.Frame(f,bg=self.palette[1]);field(advanced,'Title ID','Title ID (optional)');field(advanced,'Update version','Update (Auto or vN)');field(advanced,'Game name','Game name (analysis)')
        def toggle():
            if advanced.winfo_manager():advanced.pack_forget();adv.configure(text='Advanced options +')
            else:advanced.pack(fill='x',before=r);adv.configure(text='Advanced options −')
        adv=self.button(f,'Advanced options +',toggle);adv.pack(anchor='w',pady=3)
        if self.vars['Title ID'].get() or self.vars['Update version'].get().lower() not in ('','auto'):advanced.pack(fill='x');adv.configure(text='Advanced options −')
        r=tk.Frame(f,bg=self.palette[1]);r.pack(fill='x',pady=10)
        self.analyze=self.button(r,'Build game' if sys.platform=='darwin' else 'Build IPA',self.start_next_windows if sys.platform=='win32' else self.start_mac077,True);self.analyze.pack(side='left');self.analyze.configure(state='disabled' if self.running else 'normal')
        self.button(r,'Add to queue',lambda:self.start_next_windows(enqueue=True) if sys.platform=='win32' else self.start_mac077(enqueue=True)).pack(side='left',padx=6)
        self.button(r,'Inspect input',self.start_independent_audit).pack(side='left',padx=6)
        if sys.platform=='win32':
            from fusioncore.next_windows import CHIPS
            self.device_target=getattr(self,'device_target',tk.StringVar(value='auto'))
            targetrow=tk.Frame(f,bg=self.palette[1]);targetrow.pack(fill='x',pady=4)
            self.label(targetrow,'Target device',10,True,bg=self.palette[1]).pack(side='left',padx=(0,10))
            ttk.Combobox(targetrow,textvariable=self.device_target,values=CHIPS,state='readonly',width=18).pack(side='left')
            self.label(f,'A14–A16: registered Switch 1 beta. A13: not enabled. Target selection is a compatibility gate, not proof of device support.',9,bg=self.palette[1],wraplength=680,justify='left').pack(anchor='w')
            self.label(f,'Exact registered game/update required. Newer engine is a validation candidate; an IPA must still be tested on the device.',9,bg=self.palette[1],wraplength=680,justify='left').pack(anchor='w',pady=3)
            tools=tk.Frame(f,bg=self.palette[1]);tools.pack(fill='x',pady=4)
            self.button(tools,'Guided setup',self.guided_setup,True).pack(side='left',padx=(0,6))
            self.button(tools,'Select SDK',lambda:self.configure_next('ios_sdk')).pack(side='left')
            self.button(tools,'Select Metal',lambda:self.configure_next('metal_dir')).pack(side='left',padx=4)
            imports=tk.Frame(f,bg=self.palette[1]);imports.pack(fill='x',pady=4)
            self.button(imports,'Import Metal ZIP',lambda:self.setup_next_tools(import_zip=True)).pack(side='left')
            self.button(imports,'Apple downloads',self.open_apple_tools).pack(side='left',padx=4)
            self.button(imports,'Game profiles',self.next_catalog).pack(side='left',padx=4)
            self.label(f,'First run: Setup all tools installs the supported dependencies automatically. Apple Metal and SDK must come from authorized downloads.',9,bg=self.palette[1],wraplength=680,justify='left').pack(anchor='w')
            self.label(f,'Previous installations and engine caches remain untouched.',9,bg=self.palette[1]).pack(anchor='w',pady=4)
        if sys.platform=='darwin':
            self.mac_target=getattr(self,'mac_target',tk.StringVar(value='mac-app'))
            targets=tk.Frame(f,bg=self.palette[1]);targets.pack(fill='x',pady=4)
            self.label(targets,'Output target',10,True,bg=self.palette[1]).pack(side='left')
            ttk.Combobox(targets,textvariable=self.mac_target,values=('ios','mac-app'),state='readonly',width=18).pack(side='left',padx=8)
            self.button(targets,'Setup Mac tools',self.setup_mac077,True).pack(side='left',padx=4)
            self.button(targets,'Game profiles',self.mac_catalog077).pack(side='left')
            self.button(f,'Install signed iOS app',self.install_signed_ios).pack(anchor='w',pady=5)
            self.label(f,'ios = iPhone IPA · mac-app = native Mac game app. Requires Apple Silicon, Xcode and Metal; registered game versions only.',9,bg=self.palette[1],wraplength=680,justify='left').pack(anchor='w',pady=4)
        self.button(r,'Open output',self.open_output).pack(side='right')
        tk.Label(f,textvariable=self.stage,bg=self.palette[1],fg=self.palette[4],font=('Segoe UI',10),wraplength=690,justify='left').pack(anchor='w')
        groups=[('01  /  Independent Core', [('Prepare game modules',self.start_prepare),('Check game input',self.start_independent_audit),('AOT compiler test IPA',self.start_smoke),('Find iOS compiler',self.start_autotools),('Toolchain probe',self.start_toolprobe)]),
                ('02  /  Advanced tools', [('NSO header survey (analysis only)',self.start_survey),('Private Mac build guide',self.cloud_guide)]),
                ('03  /  GPU diagnostics', [('GPU test IPA',lambda:self.start_smoke(gpu=True)),('GPU report',self.start_gpu_import)])]
        for title,actions in groups:
            box=tk.Frame(self.content,bg=self.palette[1],padx=16,pady=12);box.pack(fill='x',padx=25,pady=6);self.label(box,title,12,bold=True,bg=self.palette[1]).pack(anchor='w',pady=(0,8));grid=tk.Frame(box,bg=self.palette[1]);grid.pack(fill='x')
            for i,(label,action) in enumerate(actions):
                self.button(grid,label,action).grid(row=i//2,column=i%2,sticky='ew',padx=4,pady=4);grid.columnconfigure(i%2,weight=1,uniform='tools')
        self.label(self.content,'Independent mode prepares verified NUP or extracted ExeFS modules and compiles bounded ARM64 regions into C++. Original diagnostic IPAs only. Full Nintendo game IPA compilation is not implemented.',10,True,wraplength=690,justify='left').pack(anchor='w',padx=25,pady=12)
    def open_apple_tools(self):
        import webbrowser
        from fusioncore.tool_setup import APPLE_DOWNLOADS
        webbrowser.open(APPLE_DOWNLOADS)
    def guided_setup(self):
        if self.running:return
        if not messagebox.askyesno('Guided setup','Select your authorized iPhoneOS SDK and optional official Metal ZIP now? Choose No to check the existing configuration.'):return self.setup_next_tools()
        sdk=filedialog.askdirectory(title='Choose authorized iPhoneOS SDK folder')
        if not sdk:return
        metal=None
        if messagebox.askyesno('Metal tools','Import an official Apple Metal ZIP? Choose No to keep the existing Metal tools.'):
            metal=filedialog.askopenfilename(title='Choose official Apple Metal ZIP',filetypes=[('ZIP archive','*.zip')])
            if not metal:return
        from fusioncore.tool_setup import setup
        def work():
            job=setup(self.base,sdk=sdk,metal_zip=metal,log=lambda line:self.events.put(('line',line)))
            return ('Toolchain compile, link and Metal checks passed.',str(job))
        self.run('Guided tool setup',work)
    def setup_next_tools(self,import_zip=False):
        if self.running:return
        from fusioncore.tool_setup import setup
        path=None
        if import_zip:
            path=filedialog.askopenfilename(title='Choose official Apple Metal Developer Tools ZIP',filetypes=[('ZIP archive','*.zip')])
            if not path:return
        if not messagebox.askyesno('NXFusion dependency setup','Prepare the pinned engine and install missing supported dependencies? Internet access is required on first use. Apple tools are not downloaded automatically. Only select Metal archives obtained from Apple.'):return
        def work():
            job=setup(self.base,metal_zip=path,log=lambda line:self.events.put(('line',line)))
            return ('Toolchain preflight passed. Game compilation and device tests are separate.',str(job))
        self.run('NXFusion dependency setup',work)
    def configure_next(self,key):
        if self.running:return
        from fusioncore.next_windows import configure
        folder=filedialog.askdirectory(title='Choose authorized iPhoneOS SDK' if key=='ios_sdk' else 'Choose Apple Metal tools folder')
        if not folder:return
        try:configure(self.base,key,folder);self.write('Updated engine tool path saved.','ok')
        except Exception as e:messagebox.showerror('Tool configuration',str(e))
    def next_catalog(self):
        if self.running:return
        from fusioncore.next_windows import inventory
        out=filedialog.askdirectory(title='Save registered profile catalog')
        if not out:return
        def work():
            path,count=inventory(self.base,out,log=lambda line:self.events.put(('line',line)))
            return (f'{count} registered profiles; gameplay not verified.',str(path.parent))
        self.run('Preparing registered game profiles',work)
    def start_next_windows(self,enqueue=False):
        if self.running and not enqueue:return
        args=self.build_inputs(auto=True)
        if not args:return
        from fusioncore.next_windows import build, package_input
        chip=self.device_target.get()
        if chip=='a13':return messagebox.showerror('A13','iPhone 11 support is not enabled; separate Metal and CPU validation is required.')
        keys=None
        try: is_package=package_input(args[0])
        except (OSError,ValueError,RuntimeError) as e:return messagebox.showerror('Game source',str(e))
        if is_package:
            keys=filedialog.askopenfilename(title='Select authorized local key file')
            if not keys:return
        if not messagebox.askyesno(f'NXFusion {VERSION} • Build IPA','Build this registered game for iPhone? First use downloads the reviewed source and dependencies. Close any older NXFusion build first. The new upstream revision is not yet a merged release. Existing games and settings remain.'):return
        game_id=self.selected if any(g['id']==self.selected and g['module']==args[0] for g in self.data['games']) else None
        work=self.build_work('windows',chip,args,keys,game_id)
        self.submit_build('Windows IPA · '+(self.vars['Game name'].get() or Path(args[0]).stem),work,enqueue,args=args,backend='windows',target=chip)
    def setup_mac077(self):
        if self.running:return
        if not messagebox.askyesno('NXFusion Mac setup','Prepare pinned NXFusion game builder and install Homebrew dependencies? Xcode and Metal must already be installed from Apple.'):return
        from fusioncore.mac077 import setup
        target=self.mac_target.get()
        def work():
            slot=setup(self.base,log=lambda line:self.events.put(('line',line)),target=target)
            return (f'{target} compiler, link and Metal probes passed; gameplay not verified.',str(slot))
        self.run('NXFusion macOS setup',work)
    def mac_catalog077(self):
        if self.running:return
        from fusioncore.mac077 import inventory
        out=filedialog.askdirectory(title='Save registered game catalog')
        if not out:return
        def work():
            path,count=inventory(self.base,out,log=lambda line:self.events.put(('line',line)))
            return (f'{count} registered profiles; not verified gameplay.',str(path.parent))
        self.run('NXFusion macOS profile catalog',work)
    def start_mac077(self,enqueue=False):
        if self.running and not enqueue:return
        args=self.build_inputs(auto=True)
        if not args:return
        from fusioncore.mac077 import build,require_mac
        from fusioncore.next_windows import package_input
        try:
            require_mac();is_package=package_input(args[0])
        except Exception as e:return messagebox.showerror('NXFusion Mac build',str(e))
        keys=None
        if is_package:
            keys=filedialog.askopenfilename(title='Select authorized local key file')
            if not keys:return
        target=self.mac_target.get()
        game_id=self.selected if any(g['id']==self.selected and g['module']==args[0] for g in self.data['games']) else None
        work=self.build_work('mac',target,args,keys,game_id)
        self.submit_build(target+' · '+(self.vars['Game name'].get() or Path(args[0]).stem),work,enqueue,args=args,backend='mac',target=target)
    def start_managed_upstream(self,source_sync=False):
        if self.running:return
        args=self.build_inputs(auto=True)
        if not args:return
        from fusioncore.managed_upstream import backend,build
        try:backend()
        except Exception as e:return messagebox.showerror('Upstream build',str(e))
        prompt=('Experimentally merge the November Windows fork and December 9 upstream revision in a separate checkout? Downloads full Git histories; merge conflicts stop the build. ASTC source is retained in NXFusion, but the merged renderer is unverified.' if source_sync else 'Use the attributed NXNative-derived runtime for this build? The first run downloads pinned source automatically. Your own unencrypted NUP or complete dump is required. A configured iOS/Metal toolchain is still required. This is not the independent compiler, and gameplay is unverified.')
        if not messagebox.askyesno('Optional upstream game builder',prompt):
            return
        game_id=self.selected if any(g['id']==self.selected and g['module']==args[0] for g in self.data['games']) else None
        def work():
            job=build(self.base,*args,log=lambda line:self.events.put(('line',line)),source_sync=source_sync)
            ipa=Path(job)/'game.ipa'
            if game_id and ipa.is_file():self.events.put(('artifact',(game_id,str(ipa))))
            return ('Upstream IPA structure verified; sign and test on your device.',str(job))
        self.run('Managed upstream game compilation',work)
    def cloud_guide(self):
        messagebox.showinfo("Private cloud build", "Read CLOUD-BUILD.md in this release. GitHub Actions can run the pinned runtime on Apple Silicon from your Windows browser. Private repository only; no automatic upload. Cloud build not yet tested; runner quotas, disk and signing still apply.")
    def start_engine_setup(self):
        if self.running:return
        from fusioncore.engine import setup
        parent=filedialog.askdirectory(title='Choose parent directory for new NXFusion-Runtime-046 folder')
        if not parent:return
        source=None
        if messagebox.askyesno('Runtime base','Reuse your existing reference checkout instead of fetching from GitHub?'):
            source=filedialog.askdirectory(title='Select existing reference checkout')
            if not source:return
        dest=Path(parent)/'NXFusion-Runtime-046'
        def work():
            setup(dest,source,log=lambda line:self.events.put(('line',line)))
            return ('Pinned source branch created. Full iOS compilation still requires Apple Silicon.',str(dest))
        self.run('Setting up NXFusion runtime branch',work)
    def start_engine_catalog(self):
        if self.running:return
        from fusioncore.engine import catalog
        root=filedialog.askdirectory(title='Select local NXFusion runtime source')
        if not root:return
        import tempfile
        out=Path(self.vars['Output directory'].get())
        def work():
            data=catalog(root);out.mkdir(parents=True,exist_ok=True)
            job=Path(tempfile.mkdtemp(prefix='engine-catalog-',dir=out));(job/'catalog.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            self.events.put(('line',f"[Catalog] {data['profile_count']} profiles; not device-verified compatibility"))
            return ('Engine catalog saved.',str(job))
        self.run('Reading actual game profiles',work)
    def start_p3r_probe(self):
        if self.running:return
        from fusioncore.engine import p3r_probe
        source=filedialog.askopenfilename(title='Select extracted Persona 3 Reload v262144 main')
        if not source:return
        out=Path(self.vars['Output directory'].get())/('P3R-probe-'+uuid.uuid4().hex[:8])
        def work():
            path=p3r_probe(source,out,log=lambda line:self.events.put(('line',line)))
            return ('Read-only reservation diagnostic saved.',str(path.parent))
        self.run('Inspecting P3R reservation instructions',work)
    def start_p3r_install(self):
        if self.running:return
        from fusioncore.p3r_patch import install,preflight
        if not messagebox.askyesno('Experimental source patch','First check the original Persona 3 Reload executable, then modify a clean local source branch only if the candidate matches. Still untested on device. Continue?'):return
        root=filedialog.askdirectory(title='Choose clean NXFusion runtime source branch')
        if not root:return
        module=filedialog.askopenfilename(title='Select extracted Persona 3 Reload v262144 main')
        if not module:return
        out=self.vars['Output directory'].get().strip()
        if not out:return messagebox.showerror('Output','Choose output directory')
        def work():
            job,report=preflight(root,module,out,log=lambda line:self.events.put(('line',line)))
            if report['status']!='candidate_match_only':return ('Candidate blocked; source unchanged. Review report.',str(job))
            install(root,log=lambda line:self.events.put(('line',line)))
            return ('Experimental source patch installed after raw-module check; game not tested.',str(job))
        self.run('Checking and installing exact-build experiment',work)
    def start_autotools(self):
        if self.running:return
        from fusioncore.autotools import select
        roots=[]
        while True:
            root=filedialog.askdirectory(title='Select trusted LLVM / compiler installation folder')
            if not root:return
            roots.append(root)
            if len(roots)>=4 or not messagebox.askyesno('Additional compiler','Add another trusted LLVM folder to test?'):break
        out=self.vars['Output directory'].get().strip()
        if not out:return messagebox.showerror('Output','Choose output directory')
        def work():
            job,report=select(roots,out,log=lambda line:self.events.put(('line',line)))
            return ('Toolchain selection: '+report['status']+'; no game compiled.',str(job))
        self.run('Testing trusted compiler candidates',work)
    def start_toolprobe(self):
        if self.running:return
        from fusioncore.toolprobe import probe
        clang=filedialog.askopenfilename(title='Choose trusted clang executable')
        if not clang:return
        linker=filedialog.askopenfilename(title='Choose trusted Mach-O ld64.lld executable')
        if not linker:return
        out=self.vars['Output directory'].get()
        def work():
            job,report=probe(clang,linker,out,log=lambda line:self.events.put(('line',line)))
            return ('Toolchain: '+report['status']+'; no game compiled.',str(job))
        self.run('Testing actual iOS toolchain',work)
    def start_smoke(self,gpu=False):
        if self.running:return
        from fusioncore.iosbuild import build_smoke
        from fusioncore.gpu_probe import build_gpu_probe
        if not messagebox.askyesno('Native compiler test','Compile an original test app, not a commercial game. The AOT test includes branches and checked memory. Select your installed Clang, Mach-O linker and authorized iPhoneOS SDK. Continue?'):return
        clang=filedialog.askopenfilename(title='Select clang executable')
        if not clang:return
        linker=filedialog.askopenfilename(title='Select ld64.lld executable')
        if not linker:return
        sdk=filedialog.askdirectory(title='Select authorized iPhoneOS SDK')
        if not sdk:return
        out=self.vars['Output directory'].get().strip()
        if not out:return messagebox.showerror('Output','Choose output directory')
        def work():
            job=(build_gpu_probe if gpu else build_smoke)(clang,linker,sdk,out,log=lambda line:self.events.put(('line',line)))
            return ('Original smoke-test IPA produced; not a game. Signing and device test required.',str(job))
        self.run('Independent native compiler test',work)
    def pick(self,k):
        if k=='Output directory':p=filedialog.askdirectory(title='Select output directory')
        else:p=filedialog.askopenfilename(title='Select unencrypted NUP or extracted executable',filetypes=[('Game packages','*.nup *.nsp *.xci *.nsz *.xcz'),('NSO executable','*.nso'),('All files','*')])
        if p:
            self.vars[k].set(p)
            if k=='Executable':self.reset_source(p)
    def pick_source_folder(self):
        p=filedialog.askdirectory(title='Select extracted ExeFS or game folder')
        if p:self.reset_source(p)
    def reset_source(self,path):
        self.selected=None
        self.vars['Executable'].set(path)
        self.vars['Game name'].set('')
        self.vars['Title ID'].set('')
        self.vars['Update version'].set('Auto')
    def build_inputs(self,auto=False):
        source,tid,name,ver,output=(v.get().strip() for v in self.vars.values())
        if not source or not Path(source).exists() or not output or (tid and not re.fullmatch(r'[0-9a-fA-F]{16}',tid)) or (ver.lower() not in ('','auto') and not re.fullmatch(r'v\d+',ver)):
            messagebox.showerror('Check inputs','Select an existing game and output folder. Title ID is optional; update defaults to Auto.');return None
        if not auto and (not tid or ver.lower() in ('','auto')):
            messagebox.showerror('Advanced tools','This legacy tool requires an explicit title ID and update.');return None
        return source,tid,ver,output
    def start_survey(self):
        if self.running:return
        source=Path(self.vars['Executable'].get())
        if source.is_dir() or source.suffix.lower()=='.nup':
            self.write('Game container or folder selected; using input inspection instead of NSO header survey.','info')
            return self.start_independent_audit()
        if source.is_file():
            with source.open('rb') as f:magic=f.read(4)
            if magic!=b'NSO0':
                messagebox.showerror('Header survey','This is not an extracted NSO0 executable. Choose an extracted ExeFS/main file, or choose a complete NUP and Build game IPA (upstream).');return
        return super().start_survey()
    def start_prepare(self):
        if self.running:return
        args=self.build_inputs(auto=True)
        if not args:return
        def work():
            from fusioncore.independent import prepare_input
            from fusioncore.auto_input import detect
            source,title,version,out=args;d=detect(source,title,version,game=False)
            job=prepare_input(d['source'],d['title'],d['version'],out,log=lambda line:self.events.put(('line',line)))
            report=json.loads((Path(job)/'input-audit.json').read_text(encoding='utf-8'))
            for warning in report['warnings']:self.events.put(('line',warning))
            return ('Modules prepared for analysis only. No native game IPA created.',str(job))
        self.run('Preparing verified NSO modules',work)
    def start_independent_audit(self):
        if self.running:return
        args=self.build_inputs(auto=True)
        if not args:return
        from fusioncore.independent import inspect_input
        from fusioncore.build import dump_json
        import tempfile
        def work():
            source,title,version,out=args
            from fusioncore.auto_input import detect
            d=detect(source,title,version,game=False)
            report,_=inspect_input(d['source'],d['title'],d['version']);out=Path(out);out.mkdir(parents=True,exist_ok=True)
            job=Path(tempfile.mkdtemp(prefix='independent-audit-',dir=out));dump_json(job/'input-audit.json',report)
            for warning in report['warnings']:self.events.put(('line',warning))
            return ('Independent input inspection complete; game playback unverified.',str(job))
        self.run('Inspecting game input without external runtime',work)
    def choose_windows_engine(self):
        p=self.data.get('windows_engine','')
        if isinstance(p,str) and Path(p,'win','build_ipa_windows.py').is_file():return p
        p=filedialog.askdirectory(title='Select NXFusion Windows runtime source')
        if p:self.data['windows_engine']=p;save_state(self.path,self.data)
        return p
    def start_windows_setup(self):
        if self.running:return
        from fusioncore.windows_build import setup
        parent=filedialog.askdirectory(title='Choose parent for new NXFusion-Windows-047 folder')
        if not parent:return
        ref=None
        if messagebox.askyesno('Local checkout','Reuse a trusted checkout of the reviewed Windows source instead of downloading?'):
            ref=filedialog.askdirectory(title='Select trusted Windows source checkout')
            if not ref:return
        gpu_astc=messagebox.askyesno('GPU texture conversion','Prepare the optional reviewed GPU texture hook? CPU fallback remains available; device gameplay is not yet certified.')
        dest=Path(parent)/'NXFusion-Windows-047'
        self.data['windows_engine']=str(dest);save_state(self.path,self.data)
        def work():
            setup(dest,ref,log=lambda line:self.events.put(('line',line)),gpu_astc=gpu_astc)
            return ('Windows runtime source ready. Run Windows tool check next.',str(dest))
        self.run('Setting up local Windows source fork',work)
    def start_windows_doctor(self):
        if self.running:return
        from fusioncore.windows_build import doctor
        root=self.choose_windows_engine()
        if not root:return
        def work():
            code=doctor(root,log=lambda line:self.events.put(('line',line)))
            if code:raise RuntimeError('Missing Windows dependencies; review console.')
            return ('Dependency check passed; full game still untested.',root)
        self.run('Checking Windows dependencies',work)
    def start_windows_preflight(self):
        if self.running:return
        from fusioncore.windows_preflight import preflight
        root=self.choose_windows_engine()
        if not root:return
        out=Path(self.vars['Output directory'].get())
        def work():
            job,report=preflight(root,out,log=lambda line:self.events.put(('line',line)))
            if report['status']!='toolchain_preflight_passed':raise RuntimeError('Toolchain preflight failed. Report: '+str(job))
            return ('Compiler, linker and Metal probes passed; device untested.',str(job))
        self.run('Probing configured Windows compiler',work)
    def start_renderer_validation(self):
        if self.running:return
        from fusioncore.renderer_validate import validate
        root=self.choose_windows_engine()
        if not root:return
        decoder=filedialog.askopenfilename(title='Choose installed Arm astcenc (Cancel for CPU-only check)')
        out=Path(self.vars['Output directory'].get())
        def work():
            job,report=validate(root,out,decoder=decoder or None,log=lambda line:self.events.put(('line',line)))
            if report['status']=='failed':raise RuntimeError('Renderer validation failed. Report: '+str(job))
            return (report['status']+'; no gameplay claim.',str(job))
        self.run('Comparing production CPU renderer',work)
    def start_validated_renderer(self):
        if self.running:return
        from fusioncore.renderer_validate import validate_and_install
        root=self.choose_windows_engine()
        if not root:return
        decoder=filedialog.askopenfilename(title='Select trusted installed Arm astcenc')
        if not decoder:return
        if not messagebox.askyesno('Validate and install','Compile the original and updated CPU renderer, independently decode both outputs, and install only if all checks pass? This is CPU-only validation.'):
            return
        out=Path(self.vars['Output directory'].get())
        def work():
            job,report=validate_and_install(root,out,decoder=decoder,log=lambda line:self.events.put(('line',line)))
            return (report['status']+'; device still untested.',str(job))
        self.run('Validating renderer before installation',work)
    def start_renderer_patch(self):
        if self.running:return
        from fusioncore.runtime_patch import install
        root=self.choose_windows_engine()
        if not root:return
        if not messagebox.askyesno('Experimental CPU ASTC','Modify only the exact pinned renderer file? This is an experimental CPU quality change, not a GPU or gameplay fix. Existing edits will not be overwritten.'):return
        def work():
            result=install(root);self.events.put(('line',str(result)))
            return ('Experimental CPU renderer patch installed; rebuild and test on device.',root)
        self.run('Applying reviewed renderer experiment',work)
    def start_nvn_gpu_patch(self,remove=False):
        if self.running:return
        from fusioncore.nvn_gpu_patch import install
        root=self.choose_windows_engine()
        if not root:return
        if not messagebox.askyesno('GPU renderer source','Restore the original renderer source?' if remove else 'Install the reviewed GPU hook into this source checkout? Subsequent local Windows builds automatically request GPU conversion; CPU fallback remains available. Rebuild and device testing are required.'):
            return
        def work():
            result=install(root,remove);self.events.put(('line',str(result)))
            return (result['status']+'; rebuild required.',root)
        self.run('Preparing GPU renderer source',work)
    def start_gpu_import(self):
        if self.running:return
        from fusioncore.gpu_probe import import_device_report
        import json
        device=filedialog.askopenfilename(title='Select copied iPhone gpu-report.json',filetypes=[('JSON','*.json')])
        if not device:return
        build=filedialog.askopenfilename(title='Select original diagnostic build-report.json',filetypes=[('JSON','*.json')])
        if not build:return
        ipa=filedialog.askopenfilename(title='Select original unsigned FusionGPUProbe.ipa',filetypes=[('IPA','*.ipa')])
        if not ipa:return
        def work():
            report=import_device_report(build,device,ipa)
            self.events.put(('line',json.dumps(report,indent=2)))
            return (report['status']+'; synthetic diagnostic only, not gameplay.',str(Path(build).parent))
        self.run('Matching GPU diagnostic report',work)
    def start_renderer_audit(self):
        if self.running:return
        from fusioncore.renderer_audit import audit
        import tempfile,json
        root=self.choose_windows_engine()
        if not root:return
        out=Path(self.vars['Output directory'].get()).expanduser()
        def work():
            data=audit(root);out.mkdir(parents=True,exist_ok=True)
            job=Path(tempfile.mkdtemp(prefix='renderer-audit-',dir=out))
            (job/'renderer.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            for f in data['files']:self.events.put(('line',f"[Renderer] {f['status']}: {f['path']}"))
            self.events.put(('line',data['note']))
            return (data['status']+'; hardware verification required.',str(job))
        self.run('Auditing Windows renderer source',work)
    def start_game_audit(self):
        if self.running:return
        args=self.build_inputs()
        if not args:return
        root=self.choose_windows_engine()
        if not root:return
        from fusioncore.game_compat import audit
        from fusioncore.windows_build import status
        import tempfile
        def work():
            status(root);source,title,version,out=args
            data=audit(root,source,title,version);out=Path(out);out.mkdir(parents=True,exist_ok=True)
            job=Path(tempfile.mkdtemp(prefix='game-compat-',dir=out))
            (job/'game-compat.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            self.events.put(('line','[Game compatibility] '+data['status']))
            if data['profile']:
                self.events.put(('line','[Profile] '+str(data['profile']['recommended'] or 'No preferred version'))) 
            for v in data['blockers']+data['warnings']:self.events.put(('line',v))
            return ('Game input audit complete; gameplay still requires device testing.',str(job))
        self.run('Checking game and installed profile',work)
    def start_windows_catalog(self):
        if self.running:return
        from fusioncore.windows_build import profiles
        import tempfile
        root=self.choose_windows_engine()
        if not root:return
        out=Path(self.vars['Output directory'].get())
        def work():
            data=profiles(root);out.mkdir(parents=True,exist_ok=True)
            job=Path(tempfile.mkdtemp(prefix='windows-catalog-',dir=out));(job/'catalog.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            self.events.put(('line',f"[Catalog] {data['profile_count']} source profiles; not verified playable"))
            return ('Windows profile catalog saved.',str(job))
        self.run('Reading Windows engine profiles',work)
    def start_fork(self):
        if self.running:return
        args=self.build_inputs()
        if not args:return
        if sys.platform=='win32':
            from fusioncore.windows_build import build,profile_state
            engine=self.choose_windows_engine()
            if not engine:return
            try:state=profile_state(engine,args[1],args[2])
            except Exception as e:return messagebox.showerror('Windows runtime',str(e))
            experimental=state!='exact_version_listed'
            if experimental and not messagebox.askyesno('Experimental profile','This game version is not explicitly listed. Try an unverified build? It may fail or not boot.'):return
        elif sys.platform=='darwin' and platform.machine()=='arm64':
            if not messagebox.askyesno('Local source fork','Run a trusted local NXNative-derived source checkout?'):return
            engine=filedialog.askdirectory(title='Select trusted Mac source fork')
            if not engine:return
        else:return messagebox.showinfo('Native compilation','This UI supports Windows or Apple Silicon Mac source builds.')
        keys=None
        if messagebox.askyesno('Game input','Does your authorized input require a local key file?'):
            keys=filedialog.askopenfilename(title='Select local key file')
            if not keys:return
        game_id=self.selected if any(g['id']==self.selected and g['module']==args[0] and g['title_id'].upper()==args[1].upper() and g['version']==args[2] for g in self.data['games']) else None
        def work():
            emit=lambda line:self.events.put(('line',line))
            job=build(engine,*args,keys=keys,experimental=experimental,log=emit) if sys.platform=='win32' else fork_build(engine,*args,keys=keys,log=emit)
            if game_id and (Path(job)/'game.ipa').is_file():self.events.put(('artifact',(game_id,str(Path(job)/'game.ipa'))))
            return ('IPA structure verified; signing and hardware testing required.',str(job))
        self.run('Running local source-fork compiler',work)
    def page_diagnostics(self):
        self.header('Diagnostics','Tool presence checks and real guest log analysis.');f=tk.Frame(self.content,bg=self.palette[1],padx=16,pady=12);f.pack(fill='x',padx=25);self.check_labels={}
        for label in ('Python 3.10+','Capstone','LZ4','C++ compiler','Apple Metal SDK','NXFusion runtime'):
            r=tk.Frame(f,bg=self.palette[1]);r.pack(fill='x',pady=4);self.label(r,label,10,bg=self.palette[1]).pack(side='left');t=self.label(r,'Not checked',10,True,bg=self.palette[1]);t.pack(side='right');self.check_labels[label]=t
        self.button(f,'Check tools',self.check_tools).pack(side='left',pady=12);self.button(f,'Analyze guest log',self.pick_log).pack(side='left',padx=8);self.check_tools()
    def page_appearance(self):
        outer=self.content; canvas=tk.Canvas(outer,bg=self.palette[0],highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.configure(yscrollcommand=bar.set)
        body=tk.Frame(canvas,bg=self.palette[0]);item=canvas.create_window((0,0),window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        self.content=body
        try:self._appearance_body()
        finally:self.content=outer
    def _appearance_body(self):
        self.header('Appearance','Make NXFusion look the way you want.');bg,panel,field,accent,fg,muted=self.palette
        f=tk.Frame(self.content,bg=panel,padx=16,pady=12);f.pack(fill='x',padx=25);self.label(f,'COLOR THEMES',11,bold=True,bg=panel).pack(anchor='w');r=tk.Frame(f,bg=panel);r.pack(fill='x',pady=10)
        for i,(n,c) in enumerate(THEMES.items()):
            photo=ImageTk.PhotoImage(theme_art(n,(132,34)));self.photos.append(photo)
            tk.Button(r,text=n,image=photo,compound='top',bg=c[1],fg=c[4],activebackground=c[3],activeforeground=contrast(c[3]),relief='flat',highlightbackground=c[3],highlightthickness=2,pady=3,command=lambda n=n:self.theme(n)).grid(row=i//4,column=i%4,sticky='ew',padx=4,pady=3);r.columnconfigure(i%4,weight=1)
        self.button(f,'Custom accent color',self.accent,True).pack(side='left');self.button(f,'Reset accent',lambda:self.set_pref('accent','')).pack(side='left',padx=6)
        f=tk.Frame(self.content,bg=panel,padx=16,pady=12);f.pack(fill='x',padx=25,pady=10);self.label(f,'BACKGROUND',11,bold=True,bg=panel).pack(anchor='w');self.label(f,Path(self.data['wallpaper']).name if self.data['wallpaper'] else 'Built-in '+self.data['theme']+' artwork',10,True,bg=panel).pack(anchor='w',pady=5)
        r=tk.Frame(f,bg=panel);r.pack(fill='x');self.button(r,'Choose wallpaper',self.wallpaper).pack(side='left');self.button(r,'Remove wallpaper',lambda:self.set_pref('wallpaper','')).pack(side='left',padx=6)
        for k,title,hi in [('dim','Background dimming',80),('blur','Background blur',30)]:
            r=tk.Frame(f,bg=panel);r.pack(fill='x',pady=2);self.label(r,title,10,True,bg=panel,width=20,anchor='w').pack(side='left');v=tk.IntVar(value=self.data[k]);s=tk.Scale(r,from_=0,to=hi,orient='horizontal',variable=v,bg=panel,fg=fg,troughcolor=field,highlightthickness=0,length=240);s.pack(side='left');s.bind('<ButtonRelease-1>',lambda e,k=k,v=v:self.set_slider(k,v.get()))
        self.button(self.content,'Reset appearance',self.reset_appearance).pack(anchor='w',padx=25)
    def set_slider(self,k,v):self.data[k]=v;self.persist()
    def page_diagnostics(self):
        from fusioncore.diagnostics077 import snapshot
        self.header('Diagnostics','Installed NXFusion builder · real Windows toolchain checks')
        f=tk.Frame(self.content,bg=self.palette[1],padx=16,pady=12);f.pack(fill='x',padx=25);self.check_labels={}
        rows,note=snapshot(self.base)
        for label in rows:
            r=tk.Frame(f,bg=self.palette[1]);r.pack(fill='x',pady=4);self.label(r,label,10,bg=self.palette[1]).pack(side='left');t=self.label(r,'',10,True,bg=self.palette[1]);t.pack(side='right');self.check_labels[label]=t
        self.diagnostics_note=self.label(f,note,10,True,bg=self.palette[1],wraplength=680,justify='left');self.diagnostics_note.pack(anchor='w',pady=(12,4))
        buttons=tk.Frame(f,bg=self.palette[1]);buttons.pack(fill='x')
        self.diagnostics_button=self.button(buttons,'Check tools',self.check_tools,True);self.diagnostics_button.pack(side='left',pady=10)
        self.button(buttons,'Refresh report',self.refresh_diagnostics).pack(side='left',padx=8)
        self.button(buttons,'Analyze guest log',self.pick_log).pack(side='left')
        self.button(f,'Import gameplay trace',self.import_gameplay_trace).pack(anchor='w',pady=4)
        self.refresh_diagnostics()
    def import_gameplay_trace(self):
        if self.running:return
        from fusioncore.gameplay_profile import profile,load_metadata
        trace=filedialog.askopenfilename(title='Select NVN frame telemetry',filetypes=[('TSV','*.tsv'),('All files','*')])
        if not trace:return
        meta=filedialog.askopenfilename(title='Select capture metadata JSON',filetypes=[('JSON','*.json')])
        if not meta:return
        out=filedialog.asksaveasfilename(title='Save gameplay report',defaultextension='.json',filetypes=[('JSON','*.json')])
        if not out:return
        def work():
            report=profile(trace,load_metadata(meta))
            with Path(out).open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,allow_nan=False)
            self.events.put(('line',json.dumps(report,indent=2)))
            return ('Gameplay trace analyzed: '+report['capture_quality'],str(Path(out).parent))
        self.run('Analyzing gameplay telemetry',work)
    def refresh_diagnostics(self):
        from fusioncore.diagnostics077 import snapshot
        if self.page!='Diagnostics':return
        rows,note=snapshot(self.base)
        colors={'good':'#9ae6b4' if self.data['theme']!='Frost' else '#176437','warn':'#ffbc91' if self.data['theme']!='Frost' else '#994513','neutral':self.palette[5]}
        for label,(value,kind) in rows.items():
            self.check_labels[label].configure(text=value,fg=colors[kind])
        self.diagnostics_note.configure(text=note+(' A build or job is active; live checks are disabled.' if self.running else ''))
        self.diagnostics_button.configure(state='disabled' if self.running else 'normal')
    def check_tools(self):
        if self.running:return
        from fusioncore.diagnostics077 import run_check
        self.run('NXFusion real toolchain diagnostics',lambda:run_check(self.base,log=lambda line:self.events.put(('line',line))))
        self.refresh_diagnostics()
    def page_appearance(self):
        outer=self.content; canvas=tk.Canvas(outer,bg=self.palette[0],highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.configure(yscrollcommand=bar.set)
        body=tk.Frame(canvas,bg=self.palette[0]);item=canvas.create_window((0,0),window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        self.content=body
        try:self._appearance_body()
        finally:self.content=outer
    def _appearance_body(self):
        self.header('Appearance','Make NXFusion look the way you want.');bg,panel,field,accent,fg,muted=self.palette
        f=tk.Frame(self.content,bg=panel,padx=16,pady=12);f.pack(fill='x',padx=25);self.label(f,'COLOR THEMES',11,bold=True,bg=panel).pack(anchor='w');r=tk.Frame(f,bg=panel);r.pack(fill='x',pady=10)
        for i,(n,c) in enumerate(THEMES.items()):
            photo=ImageTk.PhotoImage(theme_art(n,(132,34)));self.photos.append(photo)
            tk.Button(r,text=n,image=photo,compound='top',bg=c[1],fg=c[4],activebackground=c[3],activeforeground=contrast(c[3]),relief='flat',highlightbackground=c[3],highlightthickness=2,pady=3,command=lambda n=n:self.theme(n)).grid(row=i//4,column=i%4,sticky='ew',padx=4,pady=3);r.columnconfigure(i%4,weight=1)
        self.button(f,'Custom accent color',self.accent,True).pack(side='left');self.button(f,'Reset accent',lambda:self.set_pref('accent','')).pack(side='left',padx=6)
        f=tk.Frame(self.content,bg=panel,padx=16,pady=12);f.pack(fill='x',padx=25,pady=10);self.label(f,'BACKGROUND',11,bold=True,bg=panel).pack(anchor='w');self.label(f,Path(self.data['wallpaper']).name if self.data['wallpaper'] else 'Built-in '+self.data['theme']+' artwork',10,True,bg=panel).pack(anchor='w',pady=5)
        r=tk.Frame(f,bg=panel);r.pack(fill='x');self.button(r,'Choose wallpaper',self.wallpaper).pack(side='left');self.button(r,'Remove wallpaper',lambda:self.set_pref('wallpaper','')).pack(side='left',padx=6)
        for k,title,hi in [('dim','Background dimming',80),('blur','Background blur',30)]:
            r=tk.Frame(f,bg=panel);r.pack(fill='x',pady=2);self.label(r,title,10,True,bg=panel,width=20,anchor='w').pack(side='left');v=tk.IntVar(value=self.data[k]);s=tk.Scale(r,from_=0,to=hi,orient='horizontal',variable=v,bg=panel,fg=fg,troughcolor=field,highlightthickness=0,length=240);s.pack(side='left');s.bind('<ButtonRelease-1>',lambda e,k=k,v=v:self.set_slider(k,v.get()))
        self.button(self.content,'Reset appearance',self.reset_appearance).pack(anchor='w',padx=25)
    def set_slider(self,k,v):self.data[k]=v;self.persist()
    def theme(self,n):self.data['theme']=n;self.data['accent']='';self.persist();self.apply_theme();self.show('Appearance')
    def set_pref(self,k,v):self.data[k]=v;self.persist();self.apply_theme();self.show('Appearance')
    def accent(self):
        _,c=colorchooser.askcolor(self.palette[3],parent=self)
        if c:self.set_pref('accent',c)
    def wallpaper(self):
        p=filedialog.askopenfilename(filetypes=[('Images','*.jpg *.jpeg *.png *.webp')]);
        if p:
            try:self.set_pref('wallpaper',asset_copy(p,self.base))
            except Exception as e:messagebox.showerror('Wallpaper error',str(e))
    def reset_appearance(self):
        for k in ('theme','accent','wallpaper','dim','blur'):self.data[k]=DEFAULT[k]
        self.persist();self.apply_theme();self.show('Appearance')
    def run(self,label,fn):
        if self.running:return
        if self.companion:self.companion.set_state('working')
        self.running=True;self.status.set('Working');self.stage.set(label)
        if hasattr(self,'analyze') and self.analyze.winfo_exists():self.analyze.configure(state='disabled')
        self.build_percent.set(0)
        self.progress.configure(mode='indeterminate')
        self.progress.start(15);self.write(label,'info')
        def work():
            try:self.events.put(('done',fn()))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        for _ in range(100):
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k=='phone':
                network_ui.phone_request(self,v)
                continue
            if k=='disconnected':
                if v is self.companion:network_ui.stop(self)
                continue
            if k=='lookup':
                self.online_result.set(v)
                continue
            if k=='line':
                self.write(v)
                event=re.fullmatch(r'\[(?:RomFS|Integrity)\] (\d{1,20})/(\d{1,20}) bytes \| (.+?) \| ([\d.]+) MiB/s',v)
                if event:
                    done,total=map(int,event.group(1,2))
                    action=event[3]
                    percent=min(100,100*done/total) if total else 0
                    self.progress.stop()
                    self.progress.configure(mode='determinate',value=percent)
                    self.build_percent.set(percent)
                    units,unit=('GiB',2**30) if total>=2**30 else ('MiB',2**20)
                    rate=f'  ·  {event[4]} MiB/s' if action!='Verified' else ''
                    prefix='RomFS  ·  ' if v.startswith('[RomFS]') else ''
                    self.stage.set(f'{prefix}{action}  ·  {done/unit:.2f} / {total/unit:.2f} {units}  ·  {percent:.1f}%{rate}')
                    continue
                if re.match(r'^(?:\[\d{2}:\d{2}:\d{2}\]\s*)?(?:[✓✗]\s*)?\[\d+/\d+\]',v) or v.startswith(('[Phase]','[Integrity]')):
                    if str(self.progress['mode'])=='determinate':
                        if 'unpacking:' in v:
                            continue
                        self.build_percent.set(0)
                        self.progress.configure(mode='indeterminate')
                        self.progress.start(15)
                    self.stage.set(v[:300])
                continue
            if k=='artifact':
                gid,artifact=v
                for g in self.data['games']:
                    if g['id']==gid:
                        g['artifact']=artifact
                        try:
                            if not g.get('icon'):
                                exported=Path(artifact).parent/'library-icon.jpg'
                                g['icon']=asset_copy(exported,self.base) if exported.is_file() else store_icon(inspect_art(artifact)['icon'],self.base)
                            self.persist();self.refresh_cards()
                        except Exception as e:self.write('Artwork metadata: '+str(e),'error')
                        break
                continue
            queued=not self.queue_error and self.build_queue.active is not None
            if self.companion:self.companion.set_state('complete' if k=='done' else 'failed')
            self.running=False;self.progress.stop();self.build_percent.set(0);self.progress.configure(mode='indeterminate')
            if hasattr(self,'analyze') and self.analyze.winfo_exists():self.analyze.configure(state='normal')
            if k=='done':
                msg,out=v;self.last_output=out or self.last_output;self.write(msg,'ok');self.status.set('Job complete');self.stage.set('Job complete — review output')
            else:self.write(v,'error');self.status.set('Job failed');self.stage.set('Build stopped — '+v[:180])
            if queued:
                try:
                    self.build_queue.finish(k=='done')
                except (OSError, ValueError) as e:
                    self.queue_error='Could not record the result. Review build history before restarting Studio. '+str(e)
                    self.queue_problem(self.queue_error)
                if k!='done':self.queue_active=False
                if self.page=='Queue':self.show('Queue')
                if self.queue_active:self.after_idle(self.advance_queue)
        self.poll_id=self.after(100,self.poll)
    def destroy(self):
        self.after_cancel(self.poll_id)
        self.search.trace_remove('write',self.search_trace)
        self.art_loader.shutdown(wait=True,cancel_futures=True)
        if self.library_view is not None and self.library_view.pending is not None:
            self.library_view.canvas.after_cancel(self.library_view.pending)
        self.build_queue.close()
        if self.companion:
            self.companion.stop()
            self.companion=None
        super().destroy()
        # Tcl interpreters, images and variables must be finalized on this thread.
        # Widgets and variables both hold their parent, even after Tcl destroys them.
        self.library_view=None
        self.vars.clear()
        self.photos.clear()
        for key,value in list(vars(self).items()):
            if isinstance(value,(tk.Misc,tk.Variable,ttk.Style,ImageTk.PhotoImage,tk.PhotoImage)):
                setattr(self,key,None)
if __name__=='__main__':Studio().mainloop()
