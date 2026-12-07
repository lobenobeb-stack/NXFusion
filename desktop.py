"""NXFusion Studio: local game library and private GitHub build dashboard."""
import hashlib
import json
import platform
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from desktop_core import gh, private_repo, dispatch_args, download
from library_store import Library
from benchmark import compare
from runtime_log import analyze

try:
    from PIL import Image, ImageDraw, ImageOps, ImageTk
except ImportError:
    Image = ImageDraw = ImageOps = ImageTk = None

VERSION = '0.31 Beta'
BG = '#0b1018'; PANEL = '#121b29'; SURFACE = '#1b293a'; LINE = '#26364a'
FG = '#eef5ff'; MUTED = '#9cabc0'; ACCENT = '#66e5cb'; DARK = '#0a2524'
FONT = 'Segoe UI' if platform.system() == 'Windows' else 'Helvetica Neue' if platform.system() == 'Darwin' else 'DejaVu Sans'
CHIPS = ('a14','a15','a16','a17-pro','a17-plus','a18','a19','a20')


def backdrop(item, width, height, hero=False):
    """Original geometric placeholder; optional local user artwork, never downloaded."""
    if Image is None: return None
    width, height = max(1, width), max(1, height)
    cover = item.get('cover', '') if item else ''
    if cover:
        try:
            with Image.open(cover) as im:
                if im.width * im.height > 40_000_000: raise ValueError('Image too large')
                image = ImageOps.fit(im.convert('RGB'), (width, height))
        except (OSError, ValueError, Image.DecompressionBombError):
            image = None
    else: image = None
    if image is None:
        seed = hashlib.sha256((item or {}).get('name', 'Fusion').encode()).digest()
        colors = [(26,105,111),(66,77,147),(28,105,161),(114,67,138),(124,87,52)]
        rgb = colors[seed[0] % len(colors)]
        image = Image.new('RGB', (width,height), BG)
        draw = ImageDraw.Draw(image)
        for y in range(height):
            t = y/max(height,1); draw.line((0,y,width,y), fill=tuple(int(c*(1-.55*t)) for c in rgb))
        cx,cy = int(width*.78),int(height*.35)
        for j in range(5):
            r = int(min(width,height)*(.30+j*.15))
            draw.ellipse((cx-r,cy-r,cx+r,cy+r),outline=tuple(min(255,c+25+j*7) for c in rgb),width=max(1,int(height*.008)))
        draw.polygon([(width*.53,height),(width*.76,0),(width*.85,0),(width*.62,height)],fill=tuple(max(0,c-18) for c in rgb))
        draw.polygon([(width*.68,height),(width*.92,0),(width,0),(width*.78,height)],fill=tuple(min(255,c+16) for c in rgb))
    if hero:
        overlay = Image.new('RGBA',(width,height)); d=ImageDraw.Draw(overlay)
        for x in range(width):
            alpha=int(236*(1-x/max(1,width))**1.8+12)
            d.line((x,0,x,height),fill=(9,15,25,alpha))
        image=Image.alpha_composite(image.convert('RGBA'),overlay).convert('RGB')
    return image


class Fusion(tk.Tk):
    def __init__(self, store=None):
        super().__init__(); self.title('NXFusion Studio | '+VERSION); self.geometry('1250x820'); self.minsize(940,760)
        self.configure(bg=BG); self.store=store or Library(); self.selected=self.store.items[0] if self.store.items else None
        self.q=queue.Queue(); self.busy=False; self.buttons=[]; self.runs_repo=None; self.images=[]; self.page='Library'; self.status=tk.StringVar(value='Ready  •  Local library'); self.search=tk.StringVar()
        self.fields={k:tk.StringVar(value=self.store.settings.get(k,default)) for k,default in [('repo',''),('title',''),('chip','a20'),('fmt','zip'),('version','auto'),('runner','xcode-27')]}
        self.preflight=tk.BooleanVar(value=True)
        self.setup_style(); self.header(); self.body=tk.Frame(self,bg=BG); self.body.pack(fill='both',expand=True,padx=24,pady=(8,12)); self.footer()
        self.build_log=[]; self.show('Library'); self.after(100,self.poll)
        self.protocol('WM_DELETE_WINDOW',self.close)

    def setup_style(self):
        s=ttk.Style(self); s.theme_use('clam'); s.configure('.',font=(FONT,10),background=PANEL,foreground=FG,fieldbackground=SURFACE,bordercolor=LINE,troughcolor=BG,lightcolor=LINE,darkcolor=LINE)
        s.configure('TButton',padding=(13,8),background=SURFACE,foreground=FG,borderwidth=0); s.map('TButton',background=[('active','#2b4055'),('disabled',PANEL)],foreground=[('disabled',MUTED)])
        s.configure('Primary.TButton',background=ACCENT,foreground=DARK,font=(FONT,10,'bold')); s.map('Primary.TButton',background=[('active','#a1f4e1'),('disabled','#38675f')])
        s.configure('TEntry',padding=7,insertcolor=FG); s.configure('TCombobox',padding=5,arrowsize=15); s.map('TCombobox',fieldbackground=[('readonly',SURFACE)],foreground=[('readonly',FG)],selectbackground=[('readonly',SURFACE)],selectforeground=[('readonly',FG)])
        s.configure('Treeview',rowheight=32,background=PANEL,fieldbackground=PANEL,foreground=FG,borderwidth=0); s.configure('Treeview.Heading',background=SURFACE,foreground=MUTED,font=(FONT,9,'bold'),padding=8); s.map('Treeview',background=[('selected','#28485c')],foreground=[('selected',FG)])
        s.configure('TCheckbutton',background=PANEL,foreground=FG); s.map('TCheckbutton',background=[('active',PANEL)])
        s.configure('Horizontal.TScrollbar',background=SURFACE,troughcolor=BG,arrowsize=12)

    def label(self,p,text,size=10,color=FG,bg=BG,bold=False,**kw):
        return tk.Label(p,text=text,bg=bg,fg=color,font=(FONT,size,'bold' if bold else 'normal'),**kw)
    def button(self,p,text,cmd,primary=False,remote=False):
        b=ttk.Button(p,text=text,command=cmd,style='Primary.TButton' if primary else 'TButton');
        if remote:
            self.buttons.append(b)
            if self.busy: b.configure(state='disabled')
        return b
    def header(self):
        bar=tk.Frame(self,bg=BG); bar.pack(fill='x',padx=26,pady=(18,12))
        logo=tk.Canvas(bar,width=42,height=42,bg=BG,highlightthickness=0); logo.pack(side='left',padx=(0,10)); logo.create_polygon(21,1,41,12,41,30,21,41,1,30,1,12,fill=ACCENT); logo.create_polygon(11,12,16,12,29,27,29,12,34,12,34,30,28,30,16,16,16,30,11,30,fill=BG)
        brand=tk.Frame(bar,bg=BG); brand.pack(side='left'); self.label(brand,'NXFUSION',18,bold=True).pack(anchor='w'); self.label(brand,'STUDIO   /   0.31 BETA',9,ACCENT,bold=True).pack(anchor='w')
        self.nav=tk.Frame(bar,bg=PANEL,padx=4,pady=4); self.nav.pack(side='left',padx=45); self.tabs={}
        for name in ('Library','Builds','Performance','Settings'):
            b=tk.Button(self.nav,text=name,command=lambda n=name:self.show(n),relief='flat',bd=0,highlightthickness=0,bg=PANEL,fg=MUTED,activebackground=SURFACE,activeforeground=FG,font=(FONT,10,'bold'),padx=14,pady=8,cursor='hand2'); b.pack(side='left'); self.tabs[name]=b
        self.button(bar,'+ Import IPA',self.import_ipa,True).pack(side='right')
        tk.Frame(self,bg=LINE,height=1).pack(fill='x',padx=24)
    def footer(self):
        foot=tk.Frame(self,bg=PANEL,padx=24,pady=10); foot.pack(side='bottom',fill='x'); tk.Label(foot,textvariable=self.status,bg=PANEL,fg=MUTED,font=(FONT,9)).pack(side='left'); self.label(foot,'PRIVATE BUILDS   •   nxfusion.ipa',9,ACCENT,PANEL,True).pack(side='right')
    def show(self,page):
        self.page=page
        for name,b in self.tabs.items(): b.configure(bg=SURFACE if name==page else PANEL,fg=ACCENT if name==page else MUTED)
        for child in self.body.winfo_children(): child.destroy()
        self.buttons=[]; self.images=[]
        {'Library':self.library_page,'Builds':self.build_page,'Performance':self.performance_page,'Settings':self.settings_page}[page]()
    def library_page(self):
        toolbar=tk.Frame(self.body,bg=BG); toolbar.pack(fill='x',pady=(6,10)); self.label(toolbar,'Your library',19,bold=True).pack(side='left'); self.label(toolbar,f'  {len(self.store.items)} local packages',10,MUTED).pack(side='left',padx=8)
        search=ttk.Entry(toolbar,textvariable=self.search,width=27); search.pack(side='right'); search.bind('<KeyRelease>',lambda e:self.render_cards()); self.label(toolbar,'Search',10,MUTED).pack(side='right',padx=10)
        self.hero=tk.Canvas(self.body,bg=PANEL,height=280,highlightthickness=0); self.hero.pack(fill='x'); self.hero.bind('<Configure>',lambda e:self.draw_hero())
        actions=tk.Frame(self.body,bg=BG); actions.pack(fill='x',pady=(12,15))
        self.button(actions,'Open / locate',self.open_selected,True).pack(side='left')
        self.button(actions,'Build for iPhone',self.build_selected).pack(side='left',padx=8); self.button(actions,'Change artwork',self.change_art).pack(side='left'); self.button(actions,'Remove',self.remove_selected).pack(side='left',padx=8); self.button(actions,'Import Mac app',self.import_mac).pack(side='right')
        sub=tk.Frame(self.body,bg=BG); sub.pack(fill='x'); self.label(sub,'Collection',15,bold=True).pack(side='left'); self.label(sub,'Select a card to view details',9,MUTED).pack(side='right')
        self.shelf=tk.Canvas(self.body,bg=BG,highlightthickness=0,height=193); self.shelf.pack(fill='both',expand=True,pady=(8,0)); scroll=ttk.Scrollbar(self.body,orient='horizontal',command=self.shelf.xview); self.shelf_scroll=scroll; self.shelf.configure(xscrollcommand=scroll.set); self.cards=tk.Frame(self.shelf,bg=BG); self.shelf.create_window((0,0),window=self.cards,anchor='nw'); self.cards.bind('<Configure>',lambda e:self.resize_shelf()); self.shelf.bind('<Configure>',lambda e:self.resize_shelf()); self.render_cards()
    def resize_shelf(self):
        self.shelf.configure(scrollregion=self.shelf.bbox('all'))
        if self.cards.winfo_reqwidth()>self.shelf.winfo_width():
            if not self.shelf_scroll.winfo_ismapped(): self.shelf_scroll.pack(fill='x')
        else: self.shelf_scroll.pack_forget(); self.shelf.xview_moveto(0)
    def draw_hero(self):
        if not self.hero.winfo_exists():return
        c=self.hero; w,h=c.winfo_width(),c.winfo_height(); c.delete('all'); item=self.selected
        if w<20:return
        image=backdrop(item,w,h,True)
        if image is not None: self.hero_image=ImageTk.PhotoImage(image); c.create_image(0,0,image=self.hero_image,anchor='nw')
        else: c.create_rectangle(0,0,w,h,fill=PANEL,outline='')
        c.create_text(28,29,text='FUSION COLLECTION   /   '+('LOCAL PACKAGE' if item else 'WELCOME'),fill=ACCENT,font=(FONT,10,'bold'),anchor='nw')
        title=item['name'] if item else 'Your games. One library.'
        c.create_text(28,80,text=title,fill=FG,font=(FONT,30,'bold'),width=int(w*.65),anchor='nw')
        meta=('Nintendo Switch 2' if item.get('title_id','').startswith('0400') else 'Nintendo Switch / local package' if item.get('title_id') else 'Local package') if item else 'Import your own builds to get started.'
        detail=('Version '+(item.get('version') or 'Unknown')+'  •  '+('Integrity checked at download' if item.get('verified') else 'Local import · Not verified') if item else 'Private cloud builds  /  Local artwork  /  ARM64 iOS')
        c.create_text(30,h-71,text=meta,fill=FG,font=(FONT,12,'bold'),anchor='nw',width=w-60); c.create_text(30,h-44,text=detail,fill=MUTED,font=(FONT,10),anchor='nw',width=w-60)
    def render_cards(self):
        for child in self.cards.winfo_children():child.destroy()
        self.images=[]; results=self.store.search(self.search.get());
        if not results:
            self.label(self.cards,'No matching packages. Import an IPA or download a successful private build.',11,MUTED).pack(pady=35,padx=10); return
        for item in results:
            c=tk.Canvas(self.cards,width=216,height=170,bg=BG,highlightthickness=0,cursor='hand2'); c.pack(side='left',padx=(0,12)); im=backdrop(item,212,114)
            c.create_rectangle(0,0,215,117,fill=SURFACE,outline=ACCENT if item==self.selected else LINE,width=2)
            if im is not None:
                photo=ImageTk.PhotoImage(im); self.images.append(photo); c.create_image(2,2,image=photo,anchor='nw')
            if not item.get('cover'): c.create_text(12,96,text='NX  /  '+('IPA' if item.get('kind')=='ipa' else 'MAC'),anchor='sw',fill=FG,font=(FONT,10,'bold'))
            c.create_text(3,125,text=item['name'][:31]+('…' if len(item['name'])>31 else ''),fill=FG,anchor='nw',font=(FONT,11,'bold'),width=210); c.create_text(3,151,text='Integrity checked' if item.get('verified') else 'Local import',anchor='nw',fill=ACCENT if item.get('verified') else MUTED,font=(FONT,9)); c.bind('<Button-1>',lambda e,i=item:self.select(i))
        self.shelf.xview_moveto(0)
    def select(self,item): self.selected=item; self.draw_hero(); self.render_cards()
    def import_ipa(self):
        p=filedialog.askopenfilename(title='Import your IPA',filetypes=[('iOS app','*.ipa')]);
        if p:self.add_item(p)
    def import_mac(self):
        p=filedialog.askdirectory(title='Select a macOS .app bundle');
        if p:self.add_item(p)
    def add_item(self,p,verified=False,report=None):
        try: self.selected=self.store.add(p,verified,report); self.search.set(''); self.status.set('Package added to local library'); self.show('Library')
        except Exception as e:messagebox.showerror('Import failed',str(e))
    def open_selected(self):
        if not self.selected: return self.import_ipa()
        p=Path(self.selected['path'])
        if not p.exists():return messagebox.showerror('Missing file','The local package has been moved or deleted.')
        try:
            system=platform.system()
            if system=='Darwin' and self.selected.get('kind')=='app': subprocess.Popen(['open',str(p)])
            elif system=='Darwin': subprocess.Popen(['open','-R',str(p)])
            elif system=='Windows': subprocess.Popen(['explorer', '/select,'+str(p)])
            else: subprocess.Popen(['xdg-open',str(p.parent)])
            if self.selected.get('kind')=='ipa': self.status.set('IPA located • Install on iPhone with your signing tool')
        except OSError as e:messagebox.showerror('Open failed',str(e))
    def build_selected(self):
        if self.selected and self.selected.get('title_id'):self.fields['title'].set(self.selected['title_id'])
        if self.selected and self.selected.get('chip') in CHIPS:self.fields['chip'].set(self.selected['chip'])
        self.show('Builds')
    def change_art(self):
        if not self.selected:return
        if Image is None:return messagebox.showinfo('Artwork','Install Pillow: python -m pip install Pillow')
        p=filedialog.askopenfilename(title='Choose your own artwork',filetypes=[('Images','*.png *.jpg *.jpeg *.webp')]);
        if p:
            try:
                with Image.open(p) as im:
                    if im.width*im.height>40_000_000: raise ValueError('Image too large')
                    im.verify()
                self.selected['cover']=p; self.store.save(); self.draw_hero(); self.render_cards()
            except Exception as e:messagebox.showerror('Artwork',str(e))
    def remove_selected(self):
        if self.selected and messagebox.askyesno('Remove from library','Remove this entry? Your original files will not be deleted.'):
            self.store.remove(self.selected['path']); self.selected=self.store.items[0] if self.store.items else None; self.show('Library')
    def build_page(self):
        top=tk.Frame(self.body,bg=BG); top.pack(fill='x',pady=(8,14)); self.label(top,'Build studio',20,bold=True).pack(side='left'); self.label(top,'PRIVATE MAC RUNNER  /  ARM64',10,ACCENT,bold=True).pack(side='right')
        main=tk.Frame(self.body,bg=BG); main.pack(fill='both',expand=True); main.columnconfigure(1,weight=1); main.rowconfigure(0,weight=1)
        form=tk.Frame(main,bg=PANEL,padx=18,pady=16); form.grid(row=0,column=0,sticky='ns',padx=(0,14)); right=tk.Frame(main,bg=PANEL,padx=18,pady=16); right.grid(row=0,column=1,sticky='nsew'); right.columnconfigure(0,weight=1); right.rowconfigure(1,weight=1)
        self.label(form,'NEW BUILD',11,ACCENT,PANEL,True).pack(anchor='w',pady=(0,7))
        specs=[('repo','Private GitHub repository',None),('title','Base title ID',None),('chip','Target Apple chip',CHIPS),('fmt','Archive format',('zip','nsp','xci','nsz','xcz','nup','nx')),('version','Game version',None),('runner','Mac runner',('xcode-27','xcode-27-xlarge','nxnative-mac'))]
        for key,label,choices in specs:
            self.label(form,label,9,MUTED,PANEL).pack(anchor='w',pady=(5,3)); v=self.fields[key]; w=ttk.Combobox(form,textvariable=v,values=choices,state='readonly',width=28) if choices else ttk.Entry(form,textvariable=v,width=31); w.pack(fill='x')
        ttk.Checkbutton(form,text='Preflight only',variable=self.preflight).pack(anchor='w',pady=(12,4)); self.label(form,'Uses private repository secrets.',9,MUTED,PANEL).pack(anchor='w'); self.button(form,'Start private build',self.start,True,True).pack(fill='x',pady=(12,5)); self.button(form,'Check GitHub login',self.auth,remote=True).pack(fill='x')
        self.label(right,'BUILD QUEUE',12,FG,PANEL,True).grid(row=0,column=0,sticky='w',pady=(0,10)); self.tree=ttk.Treeview(right,columns=('id','status','result','time'),show='headings',selectmode='browse');
        for k,t,w in [('id','Run ID',105),('status','Status',100),('result','Result',90),('time','Created (UTC)',155)]:self.tree.heading(k,text=t); self.tree.column(k,width=w,minwidth=65)
        self.tree.grid(row=1,column=0,sticky='nsew'); actions=tk.Frame(right,bg=PANEL); actions.grid(row=2,column=0,sticky='ew',pady=10); self.button(actions,'Refresh runs',self.refresh,remote=True).pack(side='left'); self.button(actions,'Download nxfusion.ipa',self.get,True,True).pack(side='right')
        self.log=tk.Text(right,height=7,bg=BG,fg=MUTED,wrap='word',relief='flat',highlightthickness=0,font=('Courier',10),padx=10,pady=8,state='disabled'); self.log.grid(row=3,column=0,sticky='ew'); self.fill_log(); self.render_runs()
    def fill_log(self):
        if self.page=='Builds' and hasattr(self,'log') and self.log.winfo_exists():
            self.log.configure(state='normal');self.log.delete('1.0','end');self.log.insert('end','\n'.join(self.build_log[-50:]) or 'Ready. A14–A16: Switch 1 beta only. Private repository required.');self.log.see('end');self.log.configure(state='disabled')
    def write(self,s): self.build_log.append(str(s)); self.status.set(str(s).split('\n')[0][:150]); self.fill_log()
    def task(self,fn,kind='log'):
        if self.busy:return
        self.busy=True
        for b in self.buttons:b.configure(state='disabled')
        def work():
            try:self.q.put((kind,fn()))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start();self.write('Working…')
    def poll(self):
        try:
            kind,result=self.q.get_nowait();self.busy=False
            for b in self.buttons:b.configure(state='normal')
            if kind=='runs':self.runs_repo,self.runs=result;self.render_runs();self.write(f'{len(self.runs)} runs loaded.')
            elif kind=='download':
                p=Path(result); report=json.loads((p.parent/'build-report.json').read_text(encoding='utf-8'));self.write('Verified download complete.');self.add_item(p,True,report)
            elif kind=='benchmark':
                if self.page=='Performance':self.result.configure(state='normal');self.result.delete('1.0','end');self.result.insert('1.0',json.dumps(result,indent=2));self.result.configure(state='disabled')
                self.write('Log comparison complete. Not a controlled benchmark.')
            else:self.write(('Error: ' if kind=='error' else '')+str(result))
        except queue.Empty:pass
        except Exception as e:self.write('Error: '+str(e))
        self.after(100,self.poll)
    def render_runs(self):
        if self.page!='Builds' or not hasattr(self,'tree'):return
        self.tree.delete(*self.tree.get_children())
        if self.runs_repo!=self.fields['repo'].get().strip():return
        for r in getattr(self,'runs',[]):self.tree.insert('','end',values=(r['databaseId'],r['status'],r['conclusion'] or '—',r['createdAt']))
    def auth(self):self.task(lambda:gh('auth','status') or 'GitHub CLI authenticated')
    def start(self):
        values={k:v.get().strip() for k,v in self.fields.items()};p=self.preflight.get()
        def run():
            args=dispatch_args(**values,preflight=p);private_repo(values['repo']);gh(*args);return 'Build requested. Refresh runs to see status.'
        self.task(run)
    def refresh(self):
        repo=self.fields['repo'].get().strip()
        def run():
            private_repo(repo);return repo,json.loads(gh('run','list','--repo',repo,'--workflow','build.yml','--limit','20','--json','databaseId,status,conclusion,createdAt'))
        self.task(run,'runs')
    def get(self):
        items=self.tree.selection()
        if not items:return messagebox.showinfo('Download','Select a successful build first.')
        rid=str(self.tree.item(items[0],'values')[0]); repo=self.fields['repo'].get().strip()
        if repo!=self.runs_repo:return messagebox.showerror('Repository changed','Refresh runs for the current repository.')
        dest=filedialog.askdirectory(title='Download to folder')
        if dest:self.task(lambda:download(repo,rid,dest),'download')
    def performance_page(self):
        self.label(self.body,'Performance lab',20,bold=True).pack(anchor='w',pady=(10,4));self.label(self.body,'Compare local guest logs from the same device and game. No logs are uploaded.',11,MUTED).pack(anchor='w',pady=(0,16))
        panel=tk.Frame(self.body,bg=PANEL,padx=20,pady=18);panel.pack(fill='both',expand=True);self.paths=[tk.StringVar(),tk.StringVar()]
        for i,name in enumerate(('Baseline log (NXNative / NX18)','Candidate log (NXFusion)')):
            self.label(panel,name,10,MUTED,PANEL).pack(anchor='w');row=tk.Frame(panel,bg=PANEL);row.pack(fill='x',pady=(5,12));ttk.Entry(row,textvariable=self.paths[i]).pack(side='left',fill='x',expand=True);self.button(row,'Browse',lambda n=i:self.paths[n].set(filedialog.askopenfilename(title='Choose guest log') or self.paths[n].get())).pack(side='right',padx=(10,0))
        self.button(panel,'Compare logs',self.compare_logs,True,True).pack(anchor='w',pady=5);self.result=tk.Text(panel,bg=BG,fg=FG,wrap='word',relief='flat',highlightthickness=0,padx=12,pady=12,state='disabled');self.result.pack(fill='both',expand=True,pady=(12,0))
    def compare_logs(self):
        paths=[v.get() for v in self.paths]
        def run():
            reports=[]
            for path in paths:
                with open(path,encoding='utf-8',errors='replace') as f:reports.append(analyze(f))
            return compare(*reports)
        self.task(run,'benchmark')
    def settings_page(self):
        self.label(self.body,'Settings',20,bold=True).pack(anchor='w',pady=(10,14)); panel=tk.Frame(self.body,bg=PANEL,padx=20,pady=20);panel.pack(fill='x'); self.label(panel,'BUILD WORKSPACE',11,ACCENT,PANEL,True).pack(anchor='w');self.label(panel,'Default private repository',10,MUTED,PANEL).pack(anchor='w',pady=(16,5));ttk.Entry(panel,textvariable=self.fields['repo'],width=48).pack(anchor='w'); self.button(panel,'Save preferences',self.save_settings,True).pack(anchor='w',pady=12);self.button(panel,'Check GitHub authentication',self.auth,remote=True).pack(anchor='w');self.label(panel,'Local settings only. GitHub CLI manages authentication; no secrets are saved here.',10,MUTED,PANEL,wraplength=700,justify='left').pack(anchor='w',pady=18);self.label(panel,'DEVICE SUPPORT',11,ACCENT,PANEL,True).pack(anchor='w');self.label(panel,'A14–A16: Switch 1 beta only. Switch 2 requires an eligible newer engine.\nNX18 X2.0.2 on A20; runtime and gameplay remain unchanged in this UI release.\nWindows and macOS submit builds to a configured Mac runner.',11,FG,PANEL,justify='left',wraplength=750).pack(anchor='w',pady=10)
    def save_settings(self):
        self.store.settings={k:v.get() for k,v in self.fields.items() if k!='title'};self.store.save();self.status.set('Preferences saved locally')
    def close(self):
        self.destroy()

if __name__=='__main__':
    try: Fusion().mainloop()
    except Exception as e:
        messagebox.showerror('NXFusion Studio',str(e));raise
