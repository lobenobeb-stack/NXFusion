"""Shared desktop navigation and the local Studio library for Windows and Mac."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont

from PIL import Image, ImageTk

from console_library import ORDERS, filtered_games, has_build, rounded_cover
from .desktop_art import scene
from .release import VERSION

FAMILY = {'darwin': 'Helvetica Neue', 'win32': 'Segoe UI'}.get(sys.platform, 'Helvetica')
FILTERS = ('All games', 'Favorites', 'Built games', 'Not built')
ROOT = Path(__file__).resolve().parents[1]


def art_loader():
    return ThreadPoolExecutor(max_workers=2,thread_name_prefix='Studio-art')


def face(size, bold=False):
    return (FAMILY, -size, 'bold' if bold else 'normal')


def shorten(text, font, width):
    if font.measure(text) <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo+hi+1)//2
        if font.measure(text[:mid]+'…') <= width:
            lo = mid
        else:
            hi = mid-1
    return text[:lo]+'…'


def pill(canvas, x, y, w, h, r, fill, **kwargs):
    points = [x+r,y, x+w-r,y, x+w,y, x+w,y+r, x+w,y+h-r, x+w,y+h,
              x+w-r,y+h, x+r,y+h, x,y+h, x,y+h-r, x,y+r, x,y]
    return canvas.create_polygon(points, fill=fill, smooth=True, splinesteps=24, **kwargs)


class Action(tk.Canvas):
    """A focusable desktop control that uses the same palette on Aqua and Win32."""
    def __init__(self, parent, text, fn, palette, *, active=False, compact=False, width=None):
        bg, panel, field, accent, fg, muted = palette
        self.text = text
        self.fn = fn
        self.normal = accent if active else field
        self.hover = accent if active else panel
        self.fg = fg
        font = tkfont.Font(font=face(13 if compact else 14,True))
        h = 32 if compact else 38
        w = width or (font.measure(text)+(26 if compact else 34))
        super().__init__(parent,width=w,height=h,bg=parent.cget('bg'),takefocus=1,
                         highlightthickness=0,borderwidth=0,cursor='hand2')
        from PIL.ImageColor import getrgb
        dark = sum(a*b for a,b in zip(getrgb(accent),(.299,.587,.114))) > 145
        self.body = pill(self,1,1,w-2,h-2,(h-2)//2,self.normal)
        self.create_text(w/2,h/2,text=text,font=face(13 if compact else 14,True),
                         fill=('#111522' if dark else '#ffffff') if active else fg)
        self.bind('<ButtonRelease-1>',lambda e:self.invoke() if 0<=e.x<w and 0<=e.y<h else None)
        for key in ('<Return>','<space>'):
            self.bind(key,lambda _:self.invoke())
        self.bind('<FocusIn>',lambda _:self.itemconfigure(self.body,outline=fg,width=2))
        self.bind('<FocusOut>',lambda _:self.itemconfigure(self.body,outline=''))
        self.bind('<Enter>',lambda _:self.itemconfigure(self.body,outline=accent,fill=self.hover))
        self.bind('<Leave>',lambda _:self.itemconfigure(self.body,outline=fg if self.focus_get() is self else '',fill=self.normal))

    def destroy(self):
        self.fn=None
        super().destroy()

    def invoke(self):
        self.fn()
        return 'break'


def popup(widget, commands):
    menu=tk.Menu(widget,tearoff=False)
    for name,fn in commands:
        if fn is None:
            menu.add_separator()
        else:
            menu.add_command(label=name,command=fn)
    try:
        menu.tk_popup(widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height()+3)
    finally:
        menu.grab_release()


def navigation(app, bar):
    bg,panel,field,accent,fg,muted=app.palette
    bar.configure(bg=bg,height=68)
    bar.pack_propagate(False)
    with Image.open(ROOT/'assets/nxfusion.png') as icon:
        bar.logo=ImageTk.PhotoImage(icon.resize((34,34),Image.Resampling.LANCZOS))
    brand=tk.Label(bar,text='  NXFusion',image=bar.logo,compound='left',font=face(20,True),
                   bg=bg,fg=fg,cursor='hand2')
    brand.pack(side='left',padx=(26,0))
    brand.bind('<Button-1>',lambda _:app.show('Library'))
    tk.Label(bar,text=VERSION,bg=bg,fg=muted,font=face(12)).pack(side='left',padx=8)
    tabs=tk.Frame(bar,bg=bg)
    tabs.place(relx=.5,rely=.5,anchor='center')
    for label,page in [('Library','Library'),('Builds','Build'),('Queue','Queue')]:
        if page=='Queue' and app.build_queue.pending:
            label+='  '+str(len(app.build_queue.pending))
        Action(tabs,label,lambda p=page:app.show(p),app.palette,active=page==app.page or (page=="Build" and app.page=="Advanced")).pack(side='left',padx=3)
    def show_tools():
        items=[(name,lambda p=page:app.show(p)) for name,page in
               [('Build history','History'),('Network & mobile','Network'),('Diagnostics','Diagnostics'),
                ('Appearance','Appearance'),('Console mode','Console'),('Home','Home')]]
        popup(tools,items+[('',None),('Use classic Studio',app.toggle_layout)])
    tools=Action(bar,'Tools  ▾',show_tools,app.palette)
    tools.pack(side='right',padx=(6,24))
    Action(bar,'+ Add game',app.import_game,app.palette,active=True).pack(side='right')


def primary(game):
    if has_build(game):
        return 'Play' if game['artifact'].lower().endswith('.app') and sys.platform=='darwin' else 'Open output'
    if game.get('module') and Path(game['module']).exists():
        return 'Build game'
    return 'Locate files'


def picture(game, size, prefs, hero):
    image=scene(game,size,prefs,hero)
    return image if hero else rounded_cover(image,size,10)


class Library:
    def __init__(self,app,parent):
        self.app=app
        self.pending=None
        self.paint_id=self.loader_id=None
        self.p=app.palette
        self.bg,panel,field,self.accent,self.fg,self.muted=self.p
        self.font=tkfont.Font(font=face(15,True))
        self.hero_font=tkfont.Font(font=face(46,True))
        self.frame=tk.Frame(parent,bg=self.bg)
        self.frame.pack(fill='both',expand=True)
        self.hero=tk.Canvas(self.frame,bg='#0b1022',height=330,highlightthickness=0)
        self.hero.pack(fill='x')
        self.hero.bind('<Configure>',lambda _:self.draw_hero())
        self.games=[]
        self.index=0
        self.view=app.data.get('desktop_view','Grid')
        self.mode=getattr(app,'desktop_filter',FILTERS[0])
        self.cache=OrderedDict()
        self.failed_art=set()
        self.visible={}
        self.jobs={}
        self.loader=app.art_loader
        self.toolbar=tk.Frame(self.frame,bg=self.bg)
        self.toolbar.pack(fill='x',padx=26,pady=(15,13))
        self.canvas=tk.Canvas(self.frame,bg=self.bg,highlightthickness=0,takefocus=True,yscrollincrement=1)
        self.rail=tk.Canvas(self.frame,width=10,bg=self.bg,highlightthickness=0,cursor='hand2')
        self.rail.pack(side='right',fill='y',padx=(0,8),pady=(0,8))
        self.rail.bind('<Button-1>',self.move_rail)
        self.rail.bind('<B1-Motion>',self.move_rail)
        self.canvas.pack(fill='both',expand=True,padx=(22,4),pady=(0,6))
        self.canvas.configure(yscrollcommand=self.scrolled)
        self.canvas.bind('<Configure>',lambda e:self.redraw())
        self.frame.bind('<Configure>',self.resize)
        self.frame.bind('<Destroy>',self.dispose)
        self.canvas.bind('<Button-1>',self.hit)
        self.canvas.bind('<Double-Button-1>',self.activate_card)
        for key in ('Left','Right','Up','Down','Home','End','Return','f'):
            self.canvas.bind('<'+key+'>',self.key)
        self.columns=1
        self.row_height=200
        self.row_width=200
        self.total_height=0
        self.last_range=None
        self.build_tools()
        self.refresh()
        self.canvas.focus_set()

    def dispose(self,event):
        if event.widget is not self.frame:
            return
        for token in (self.paint_id,self.loader_id):
            if token is not None:
                self.app.after_cancel(token)
        for job in self.jobs.values():
            job.cancel()
        self.jobs.clear()
        self.cache.clear()
        self.visible.clear()

    def resize(self,event):
        h=max(245,min(485,int(event.height*.49)))
        if int(self.hero.cget('height'))!=h:
            self.hero.configure(height=h)

    def build_tools(self):
        for w in self.toolbar.winfo_children():
            w.destroy()
        self.summary=tk.Label(self.toolbar,bg=self.bg,fg=self.fg,font=face(22,True))
        self.summary.pack(side='left')
        if not self.app.data['games']:
            self.search=None
            return
        self.switch=Action(self.toolbar,'List' if self.view=='Grid' else 'Grid',
                           lambda:self.set_view('List' if self.view=='Grid' else 'Grid'),self.p,compact=True)
        self.switch.pack(side='right')
        self.sort_button=Action(self.toolbar,'Sort  ▾',self.sort_options,self.p,compact=True)
        self.sort_button.pack(side='right',padx=5)
        self.filter_button=Action(self.toolbar,self.mode+'  ▾',self.filters,self.p,compact=True)
        self.filter_button.pack(side='right')
        search=tk.Frame(self.toolbar,bg=self.p[2],padx=10,pady=6)
        search.pack(side='right',padx=9)
        tk.Label(search,text='Search',bg=self.p[2],fg=self.muted,font=face(12)).pack(side='left',padx=(0,6))
        self.search=tk.Entry(search,bg=self.p[2],fg=self.fg,font=face(14),bd=0,relief='flat',
                             insertbackground=self.accent,textvariable=self.app.search,width=14,highlightthickness=0)
        self.search.pack(side='left')
        self.search.bind('<Escape>',lambda _:self.clear_search())
        self.search.bind('<Return>',lambda _:self.canvas.focus_set())

    def filters(self):
        popup(self.filter_button,[(mode,lambda m=mode:self.set_filter(m)) for mode in FILTERS])

    def sort_options(self):
        order=self.app.data['library_sort']
        popup(self.sort_button,[(('✓  ' if o==order else '')+o,lambda name=o:self.sort(name)) for o in ORDERS])

    def sort(self,order):
        self.app.data['library_sort']=order
        self.app.persist()
        self.refresh()

    def set_filter(self,mode):
        self.mode=self.app.desktop_filter=mode
        self.build_tools()
        self.refresh()

    def clear_search(self):
        self.app.search.set('')
        self.set_filter(FILTERS[0])
        self.canvas.focus_set()
        return 'break'

    def set_view(self,view):
        self.view=self.app.data['desktop_view']=view
        self.app.persist()
        self.build_tools()
        self.refresh()

    def refresh(self):
        if self.pending is not None:
            self.canvas.after_cancel(self.pending)
        self.pending=self.canvas.after(35,self.draw)

    def draw(self):
        self.pending=None
        a=self.app
        games=filtered_games(a.data['games'],a.data['favorites'],a.search.get(),
                             self.mode=='Favorites',a.data['library_sort'])
        if self.mode in ('Built games','Not built'):
            games=[g for g in games if has_build(g)==(self.mode=='Built games')]
        self.games=games
        if bool(a.data['games']) != (self.search is not None):
            self.build_tools()
        self.index=next((i for i,g in enumerate(games) if g['id']==a.selected),0)
        if games and games[self.index]['id']!=a.selected:
            a.set_selected(games[self.index])
        self.summary.configure(text=f'Collection  ·  {len(games)}' if a.data['games'] else 'Get started')
        self.draw_hero()
        self.redraw()
        self.reveal()

    def photo(self,game,size,hero,canvas,x,y,tag):
        art=tuple(str(game.get(k) or '') for k in ('cover','icon','backdrop'))
        key=(game.get('id',''),size,hero,art)
        item=canvas.create_image(x,y,anchor='nw',tags=(tag,))
        self.visible[key]=(canvas,item)
        if key in self.cache:
            self.cache.move_to_end(key)
            canvas.itemconfigure(item,image=self.cache[key])
        elif key not in self.jobs:
            prefs={k:self.app.data[k] for k in ('dim','blur','wallpaper')}
            self.jobs[key]=self.loader.submit(picture,dict(game),size,prefs,hero)
            if self.loader_id is None:
                self.loader_id=self.app.after(12,self.collect)

    def collect(self):
        self.loader_id=None
        for key,job in list(self.jobs.items()):
            if key not in self.visible:
                job.cancel()
                del self.jobs[key]
            elif job.done():
                del self.jobs[key]
                try:
                    decoded=job.result()
                except Exception as exc:
                    # A damaged artwork file must not stop the rest of the queue.
                    if key[0] not in self.failed_art:
                        self.failed_art.add(key[0])
                        self.app.write(f'Could not load local artwork ({type(exc).__name__}).','error')
                    continue
                photo=ImageTk.PhotoImage(decoded)
                self.cache[key]=photo
                c,item=self.visible[key]
                c.itemconfigure(item,image=photo)
        # Retain only one full-size banner and up to 48 offscreen thumbnails.
        for key in list(self.cache):
            if key not in self.visible and (key[2] or len(self.cache)>48):
                del self.cache[key]
        if self.jobs:
            self.loader_id=self.app.after(15,self.collect)

    def selected(self):
        return self.games[self.index] if self.games else None

    def draw_hero(self):
        c=self.hero
        w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<100:
            return
        for key in list(self.visible):
            if key[2]:
                del self.visible[key]
        c.delete('all')
        for child in c.winfo_children():
            child.destroy()
        g=self.selected()
        self.photo(g or {},(w,h),True,c,0,0,'banner')
        margin=max(34,int(w*.04))
        title='Your game library'
        info='Add a local game or link a build you already have.'
        caption='NXFUSION    /    STUDIO'
        if g:
            title=g['name']
            caption=str(g.get('platform') or 'Switch / Switch 2').upper()
            version=g.get('version') or 'Auto'
            info='   ·   '.join(filter(None,(g.get('title_id'), 'Update '+version,
                   ('Mac app' if g['artifact'].lower().endswith('.app') else 'iPhone IPA') if has_build(g) else 'No linked build')))
        elif self.app.data['games']:
            title='No matching games'
            info='Try another title or change the collection filter.'
        self.hero_font.configure(size=-min(56,max(36,w//24)))
        max_width=w-margin*2
        caption=shorten(caption,tkfont.Font(font=face(13,True)),max_width)
        info=shorten(info,tkfont.Font(font=face(15)),max_width)
        c.create_text(margin,h-201,text=caption,fill='#c8d5ff',font=face(13,True),anchor='sw')
        c.create_text(margin-2,h-133,text=shorten(title,self.hero_font,w-margin*2),
                      fill='white',font=self.hero_font,anchor='sw')
        c.create_text(margin,h-105,text=info,fill='#e0e4f1',font=face(15),anchor='sw')
        x=margin
        def action(name,fn,primary=False):
            nonlocal x
            palette=('#0b1022','#303954','#21293e','#f3f5ff','#f8faff','#a3abc0')
            btn=Action(c,name,fn,palette,active=primary)
            c.create_window(x,h-78,window=btn,anchor='nw')
            x+=btn.winfo_reqwidth()+9
            return btn
        if g:
            action(primary(g),self.activate,True)
            if has_build(g) and g.get('module') and Path(g['module']).exists():
                action('Rebuild',lambda:self.app.select(g,True))
            if has_build(g) and g['artifact'].lower().endswith('.ipa'):
                action('Export to iPhone',lambda:self.app.export_phone(g))
            action('Details',lambda:self.app.edit_game(g))
            action('★  Saved' if g['id'] in self.app.data['favorites'] else '☆  Favorite',
                   lambda:self.app.toggle_favorite(g['id']))
        elif self.app.data['games']:
            action('Clear filters',self.clear_search,True)
        else:
            action('+ Add first game',self.app.import_game,True)
            action('Open builds',lambda:self.app.show('Build'))

    def activate(self):
        game=self.selected()
        if game:
            if has_build(game):
                self.app.open_artifact(game)
            elif game.get('module') and Path(game['module']).exists():
                self.app.select(game,True)
            else:
                self.app.edit_game(game)
        return 'break'

    def key(self,event):
        if not self.games:
            return
        if event.keysym=='Return':
            return self.activate()
        if event.keysym=='f':
            self.app.toggle_favorite(self.selected()['id'])
            return 'break'
        diff={'Left':-1,'Right':1,'Up':-self.columns,'Down':self.columns,
              'Home':-len(self.games),'End':len(self.games)}
        self.choose(max(0,min(len(self.games)-1,self.index+diff[event.keysym])))
        return 'break'

    def choose(self,index):
        self.index=index
        self.app.set_selected(self.games[index])
        self.draw_hero()
        self.redraw()
        self.reveal()

    def reveal(self):
        top=(self.index//self.columns)*self.row_height
        offset=self.canvas.canvasy(0)
        h=self.canvas.winfo_height()
        if top<offset or top+self.row_height>offset+h:
            self.canvas.yview_moveto(max(0,top if top<offset else top+self.row_height-h)/max(self.total_height,1))

    def hit(self,event):
        self.canvas.focus_set()
        if not self.games:
            return
        row=int(self.canvas.canvasy(event.y)//self.row_height)
        col=int((event.x-4)//self.row_width)
        index=row*self.columns+col
        if 0<=col<self.columns and 0<=index<len(self.games):
            self.choose(index)

    def activate_card(self,event):
        if self.games:
            row=int(self.canvas.canvasy(event.y)//self.row_height)
            col=int((event.x-4)//self.row_width)
            if 0<=col<self.columns and row*self.columns+col==self.index:
                return self.activate()

    def move_rail(self,event):
        start,end=self.canvas.yview()
        self.canvas.yview_moveto(event.y/max(1,self.rail.winfo_height())-(end-start)/2)

    def scrolled(self,*_):
        start,end=self.canvas.yview()
        self.rail.delete('all')
        if end-start<1:
            height=self.rail.winfo_height()
            length=max(22,height*(end-start))
            pos=(height-length)*start/(1-(end-start))
            pill(self.rail,2,pos,6,length,3,self.p[2])
        if self.paint_id is None:
            self.paint_id=self.app.after_idle(self.paint)

    def redraw(self):
        c=self.canvas
        width=max(100,c.winfo_width()-8)
        self.columns=max(1,min(10,width//202)) if self.view=='Grid' else 1
        self.row_width=width//self.columns
        self.row_height=round((self.row_width-16)*.55)+65 if self.view=='Grid' else 80
        self.total_height=((len(self.games)+self.columns-1)//self.columns)*self.row_height
        c.configure(scrollregion=(0,0,width+8,max(c.winfo_height(),self.total_height)))
        self.last_range=None
        self.scrolled()

    def paint(self):
        self.paint_id=None
        c=self.canvas
        if not c.winfo_exists() or c.winfo_width()<100:
            return
        top=max(0,int(c.canvasy(0)))
        start=max(0,top//self.row_height-1)*self.columns
        end=min(len(self.games),((top+c.winfo_height())//self.row_height+2)*self.columns)
        if (start,end)==self.last_range:
            return
        self.last_range=(start,end)
        for key in list(self.visible):
            if not key[2]:
                del self.visible[key]
        c.delete('all')
        for child in c.winfo_children():
            child.destroy()
        if not self.games:
            self.empty()
            return
        grid=self.view=='Grid'
        favorites=set(self.app.data['favorites'])
        for i in range(start,end):
            g=self.games[i]
            x=12+(i%self.columns)*self.row_width
            y=6+(i//self.columns)*self.row_height
            w=self.row_width-16 if grid else 108
            h=self.row_height-65 if grid else 60
            if i==self.index:
                pill(c,x-4,y-4,w+8,h+8,13,self.bg,outline=self.accent,width=2)
            pill(c,x,y,w,h,10,self.p[2])
            self.photo(g,(w,h),False,c,x,y,'cover')
            tx,ty=(x,y+h+12) if grid else (x+w+20,y+8)
            text=('★  ' if g['id'] in favorites else '')+g['name']
            c.create_text(tx,ty,text=shorten(text,self.font,w if grid else self.row_width-400),
                          font=self.font,fill=self.fg,anchor='nw')
            status='No linked build'
            if has_build(g):
                status='iPhone IPA' if g['artifact'].lower().endswith('.ipa') else 'Mac app'
            elif not g.get('module') or not Path(g['module']).exists():
                status='Source missing'
            c.create_text(tx,ty+22,text=status,font=face(12),fill=self.muted,anchor='nw')
            if not grid:
                c.create_text(self.row_width-15,ty+12,text=g['title_id']+'   ·   '+g['version'],
                              font=face(13),fill=self.muted,anchor='e')

    def empty(self):
        c=self.canvas
        if self.app.data['games']:
            c.create_text(8,8,text='No games match the current search.',font=face(15),fill=self.muted,anchor='nw')
            return
        commands=[('01','Add a game','Choose a local file or folder and add cover art.',self.app.import_game),
                  ('02','Build a package','Choose a target and check your development tools.',lambda:self.app.show('Build')),
                  ('03','Connect a phone','Pair NXFusion Mobile to follow build progress.',lambda:self.app.show('Network'))]
        width=(c.winfo_width()-8)//3
        for i,(step,title,hint,fn) in enumerate(commands):
            x=4+i*width
            tag='step'+step
            pill(c,x,5,width-14,143,17,self.p[1],tags=tag)
            for y,value,size,color in [(22,step,13,self.accent),(50,title,18,self.fg),(81,hint,14,self.muted)]:
                c.create_text(x+20,y,text=value,font=face(size,y<81),fill=color,anchor='nw',
                              width=width-48,tags=tag)
            c.create_text(x+width-35,22,text='↗',font=face(18),fill=self.accent,anchor='ne',tags=tag)
            c.tag_bind(tag,'<Button-1>',lambda e,fn=fn:fn())
            c.tag_bind(tag,'<Enter>',lambda _:c.configure(cursor='hand2'))
            c.tag_bind(tag,'<Leave>',lambda _:c.configure(cursor=''))


def build_page(app, parent):
    """Use the existing builder state, queue and toolchain setup on both hosts."""
    bg,panel,field,accent,fg,muted=app.palette
    mac=sys.platform=='darwin'
    native=mac or sys.platform=='win32'
    if mac:
        if not hasattr(app,'mac_target'):
            app.mac_target=tk.StringVar(value='mac-app')
        target=app.mac_target
        choices=(('Mac application','mac-app'),('iPhone IPA','ios'))
        build=app.start_mac077
    elif native:
        from fusioncore.next_windows import CHIPS
        if not hasattr(app,'device_target'):
            app.device_target=tk.StringVar(value='auto')
        target=app.device_target
        choices=[('Automatic' if chip=='auto' else chip.upper(),chip) for chip in CHIPS if chip!='a13']
        build=app.start_next_windows

    page=tk.Frame(parent,bg=bg)
    page.pack(fill='x',padx=32,pady=(12,24))
    heading=tk.Frame(page,bg=bg)
    heading.pack(fill='x',pady=(0,16))
    tk.Label(heading,text='Build a game',font=face(30,True),fg=fg,bg=bg).pack(side='left')
    Action(heading,'Advanced tools',lambda:app.show('Advanced'),app.palette).pack(side='right')
    if native:
        Action(heading,'Set up tools',app.setup_mac077 if mac else app.guided_setup,
               app.palette).pack(side='right',padx=8)
    box=tk.Frame(page,bg=panel,padx=22,pady=16)
    box.pack(fill='x')
    def row(title):
        line=tk.Frame(box,bg=panel)
        line.pack(fill='x',pady=5)
        tk.Label(line,text=title,anchor='w',font=face(14,True),width=15,
                 bg=panel,fg=fg).pack(side='left')
        return line

    for name,label in [('Executable','Game source'),('Output directory','Save to')]:
        line=row(label)
        if name=='Executable':
            Action(line,'Folder',app.pick_source_folder,app.palette,compact=True).pack(side='right',padx=(6,0))
        Action(line,'Browse',lambda key=name:app.pick(key),app.palette,compact=True).pack(side='right',padx=(10,0))
        entry=tk.Entry(line,relief='flat',textvariable=app.vars[name],font=face(14),
                       highlightbackground=field,highlightcolor=accent,highlightthickness=1,
                       fg=fg,bg=bg,insertbackground=fg)
        entry.pack(side='left',fill='x',expand=True,ipady=7)
        entry.xview_moveto(1)
    if native:
        line=row('Output target' if mac else 'iPhone IPA')
        def choose(value):
            target.set(value)
            redraw()
        def options():
            popup(selector,[(label,lambda v=value:choose(v)) for label,value in choices])
        def redraw():
            nonlocal selector
            if selector is not None:
                selector.destroy()
            label=next((k for k,v in choices if v==target.get()),target.get().upper())
            selector=Action(line,label+'   ▾',options,app.palette,compact=True)
            selector.pack(side='left')
        selector=None
        redraw()
    hint=('Requires Xcode and Metal on Apple Silicon.' if mac else 'Requires the iPhoneOS SDK and Metal tools.')
    hint='Only registered games and updates can be built. '+hint if native else 'Game builds require Windows or Apple Silicon macOS. Input inspection is available here.'
    tk.Label(box,text=hint,fg=muted,bg=panel,font=face(14),wraplength=730,
             justify='left').pack(anchor='w',pady=(9,3))
    line=tk.Frame(page,bg=bg)
    line.pack(fill='x',pady=(18,10))
    if native:
        Action(line,'Build game' if mac else 'Build IPA',build,app.palette,active=True).pack(side='left',padx=(0,6))
        Action(line,'Add to queue',lambda:build(enqueue=True),app.palette).pack(side='left',padx=(0,6))
    Action(line,'Inspect input',app.start_independent_audit,app.palette,active=not native).pack(side='left')
    Action(line,'Open output',app.open_output,app.palette).pack(side='right')
    Action(line,'Build history',lambda:app.show('History'),app.palette).pack(side='right',padx=6)
    app.style.configure('Image.Horizontal.TProgressbar',troughcolor=field,background=accent,
                        borderwidth=0,lightcolor=accent,darkcolor=accent,thickness=6)
    ttk.Progressbar(page,variable=app.build_percent,maximum=100,style='Image.Horizontal.TProgressbar').pack(fill='x',pady=(0,7))
    tk.Label(page,textvariable=app.stage,bg=bg,fg=muted,font=face(14),wraplength=768,
             justify='left').pack(anchor='w')
