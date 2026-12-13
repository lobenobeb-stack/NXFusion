"""Responsive, local-art-only console library for NXFusion Studio."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageFilter, ImageEnhance

ORDERS=('Favorites first','Name A–Z','Name Z–A','Recently imported','Built first')

def has_build(game):
    path=game.get('artifact')
    return isinstance(path,str) and bool(path) and Path(path).exists() and Path(path).suffix.lower() in ('.app','.ipa')

def filtered_games(games, favorites, query='', favorite_only=False, order=ORDERS[0]):
    query=query.strip().casefold(); fav=set(favorites)
    result=[g for g in games if query in ' '.join(str(g.get(k,'')) for k in ('name','title_id','version','platform')).casefold() and (not favorite_only or g['id'] in fav)]
    if order=='Built first':result.sort(key=lambda g:(not has_build(g),g['id'] not in fav,g['name'].casefold()))
    elif order==ORDERS[3]:result.reverse()
    elif order==ORDERS[0]:result.sort(key=lambda g:(g['id'] not in fav,g['name'].casefold()))
    else:result.sort(key=lambda g:g['name'].casefold(),reverse=order==ORDERS[2])
    return result

def visible_start(count,index,slots,previous):
    slots=max(1,slots);start=max(0,min(previous,max(0,count-slots)))
    if index<start:start=index
    if index>=start+slots:start=index-slots+1
    return max(0,min(start,max(0,count-slots)))

def cinematic_backdrop(image, size, dim=45, blur=0):
    """Fade into dark edges to keep the foreground legible over bright art."""
    w,h=size;im=ImageOps.fit(image.convert('RGB'),size,method=Image.Resampling.LANCZOS)
    if blur:im=im.filter(ImageFilter.GaussianBlur(min(30,max(0,blur))))
    im=ImageEnhance.Brightness(im).enhance(1-min(80,max(0,dim))/150)
    mask=Image.new('L',(80,60)); pixels=mask.load()
    for y in range(60):
        for x in range(80):
            u=x/79;v=y/59
            a=max(.12+.53*(1-u)**2,.22+.72*v**3,.10+.60*(1-v)**5)
            pixels[x,y]=round(255*min(.94,a))
    return Image.composite(Image.new('RGB',size,(7,10,17)),im,mask.resize(size,Image.Resampling.BILINEAR))

def rounded_cover(im, size, radius=13):
    im=ImageOps.fit(im.convert('RGB'),size,method=Image.Resampling.LANCZOS).convert('RGBA')
    m=Image.new('L',size);ImageDraw.Draw(m).rounded_rectangle((0,0,size[0]-1,size[1]-1),radius=radius,fill=255);im.putalpha(m);return im

class ConsoleLibrary:
    def __init__(self,app,parent):
        self.app=app;self.parent=parent;self.start=0;self.games=[];self.images=[];self.pending=None;self.back_cache=None;self.cover_cache={};self.p=app.palette
        bg,panel,field,accent,fg,muted=self.p
        self.frame=tk.Frame(parent,bg=bg);self.frame.pack(fill='both',expand=True)
        top=tk.Frame(self.frame,bg=panel,padx=16,pady=10);top.pack(fill='x')
        app.label(top,'NXFUSION',16,bold=True,bg=panel).pack(side='left');app.label(top,'  /  COLLECTION',9,True,bg=panel).pack(side='left',padx=(0,12))
        app.button(top,'Desktop library',lambda:app.show('Library')).pack(side='right');app.button(top,'Appearance',lambda:app.show('Appearance')).pack(side='right',padx=6)
        filters=tk.Frame(self.frame,bg=bg,padx=18,pady=6);filters.pack(fill='x')
        self.all_btn=app.button(filters,'All games',lambda:self.filter(False));self.all_btn.pack(side='left')
        self.fav_btn=app.button(filters,'Favorites',lambda:self.filter(True));self.fav_btn.pack(side='left',padx=5)
        self.sort=tk.StringVar(value=app.data['library_sort']);order=ttk.Combobox(filters,state='readonly',width=17,textvariable=self.sort,values=ORDERS);order.pack(side='left',padx=4);order.bind('<<ComboboxSelected>>',self.change_sort)
        app.button(filters,'+ Import',app.import_game,True).pack(side='right')
        self.search=tk.Entry(filters,textvariable=app.search,bg=field,fg=fg,insertbackground=fg,relief='flat',width=19);self.search.pack(side='right',padx=7,ipady=7);app.label(filters,'Search',9,True).pack(side='right')
        self.canvas=tk.Canvas(self.frame,bg='#0a0e17',highlightthickness=0,takefocus=True);self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda _:self.schedule());self.canvas.bind('<Left>',lambda _:self.move(-1));self.canvas.bind('<Right>',lambda _:self.move(1));self.canvas.bind('<Home>',lambda _:self.move(-len(self.games)));self.canvas.bind('<End>',lambda _:self.move(len(self.games)));self.canvas.bind('<Return>',lambda _:self.build());self.canvas.bind('<Key-f>',lambda _:self.favorite());self.canvas.bind('<Button-1>',lambda _:self.canvas.focus_set(),add='+')
        footer=tk.Frame(self.frame,bg=panel,padx=16,pady=9);footer.pack(fill='x',side='bottom')
        self.build_btn=app.button(footer,'Open Core',self.build,True);self.build_btn.pack(side='left')
        self.edit_btn=app.button(footer,'Artwork / details',self.edit);self.edit_btn.pack(side='left',padx=6)
        self.star_btn=app.button(footer,'Favorite',self.favorite);self.star_btn.pack(side='left')
        self.output_btn=app.button(footer,'Open build',self.open_build);self.output_btn.pack(side='left',padx=6)
        app.button(footer,'Full screen',app.toggle_fullscreen).pack(side='right')
        app.label(footer,'← → Browse   •   Enter Build',9,True,bg=panel).pack(side='right',padx=10)
        self.refresh();self.canvas.focus_set()
    def filter(self,only):self.app.fav_only=only;self.start=0;self.refresh()
    def change_sort(self,_=None):self.app.data['library_sort']=self.sort.get();self.app.persist();self.refresh()
    def selected(self):return next((g for g in self.games if g['id']==self.app.selected),None)
    def refresh(self):
        a=self.app;self.games=filtered_games(a.data['games'],a.data['favorites'],a.search.get(),a.fav_only,a.data['library_sort'])
        if self.games and not self.selected():a.set_selected(self.games[0])
        self.all_btn.configure(relief='sunken' if not a.fav_only else 'flat');self.fav_btn.configure(relief='sunken' if a.fav_only else 'flat')
        g=self.selected();state='normal' if g else 'disabled'
        for b in (self.edit_btn,self.star_btn):b.configure(state=state)
        self.build_btn.configure(state='normal' if g and g.get('module') and Path(g['module']).exists() else 'disabled')
        self.output_btn.configure(state='normal' if g and g.get('artifact') and Path(g['artifact']).exists() else 'disabled')
        self.star_btn.configure(text='★ Favorited' if g and g['id'] in a.data['favorites'] else '☆ Favorite')
        self.schedule()
    def schedule(self):
        if not self.canvas.winfo_exists():return
        if self.pending is not None:self.canvas.after_cancel(self.pending)
        self.pending=self.canvas.after(30,self.draw)
    def choose(self,g):self.app.set_selected(g);self.refresh();self.canvas.focus_set()
    def move(self,d):
        if self.games:
            g=self.selected();i=self.games.index(g) if g else 0;self.choose(self.games[max(0,min(len(self.games)-1,i+d))])
        return 'break'
    def build(self):
        g=self.selected()
        if g and g.get('module') and Path(g['module']).exists():self.app.select(g,True)
        elif g and g.get('artifact') and Path(g['artifact']).exists():self.app.open_artifact(g)
        return 'break'
    def open_build(self):
        if self.selected():self.app.open_artifact(self.selected())
    def edit(self):
        if self.selected():self.app.edit_game(self.selected())
    def favorite(self):
        if self.selected():self.app.toggle_favorite(self.selected()['id'])
        return 'break'
    def draw(self):
        self.pending=None
        if not self.canvas.winfo_exists():return
        from studio import art_image,theme_art
        c=self.canvas; a=self.app;w,h=c.winfo_width(),c.winfo_height()
        if w<50 or h<50:return
        bg,panel,field,accent,fg,muted=self.p;g=self.selected();c.delete('all');self.images=[]
        # Prefer user-supplied game backdrop, then global wallpaper, then cover art.
        path=(g.get('backdrop','') if g else '') or a.data['wallpaper'] or ((g.get('cover') or g.get('icon') or '') if g else '')
        key=(path,w,h,a.data['theme'],accent,a.data['dim'],a.data['blur'])
        if self.back_cache is None or self.back_cache[0]!=key:
            im=art_image(path,'NXFusion',(w,h),accent,panel) if path else theme_art(a.data['theme'],(w,h),accent)
            blur=a.data['blur'] if path and not (g and g.get('backdrop')) else 0
            self.back_cache=(key,ImageTk.PhotoImage(cinematic_backdrop(im,(w,h),a.data['dim'],blur)))
        c.create_image(0,0,image=self.back_cache[1],anchor='nw')
        def text(x,y,s,size=11,color='#ffffff',bold=False,**kw):return c.create_text(x,y,text=s,fill=color,font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='nw',**kw)
        def click(tag,fn):c.tag_bind(tag,'<Button-1>',lambda _,fn=fn:fn());c.tag_bind(tag,'<Enter>',lambda _:c.configure(cursor='hand2'));c.tag_bind(tag,'<Leave>',lambda _:c.configure(cursor=''))
        pad=30; count=len(self.games);tile=max(76,min(158,int(h*.34),int((w-100)/5)));gap=13;top=38
        text(pad,10,'YOUR COLLECTION   /   '+str(count)+' GAME'+('S' if count!=1 else ''),10,'#dce4f4',True)
        if not g:
            text(pad,top+35,'No matching games' if a.data['games'] else 'Make it your own.',30,bold=True,width=w-65)
            text(pad,top+105,'Change your filters or import a local game to get started.',12,'#d5dce8',width=w-65)
            return
        slots=max(1,(w-2*pad+gap-48)//(tile+gap));idx=self.games.index(g);self.start=visible_start(count,idx,slots,self.start)
        # Keep the image cache bounded to the visible strip; retain it across selection changes.
        cache={}
        for j,item in enumerate(self.games[self.start:self.start+slots]):
            x=pad+24+j*(tile+gap);y=top;active=item['id']==g['id'];tag='cover'+str(j)
            c.create_rectangle(x-4,y-4,x+tile+4,y+tile+4,outline=accent if active else '#566175',width=3 if active else 1,fill='#111725',tags=(tag,))
            art=item.get('cover') or item.get('icon') or '';ck=(art,item['name'],tile,accent,panel)
            photo=self.cover_cache.get(ck)
            if photo is None:photo=ImageTk.PhotoImage(rounded_cover(art_image(art,item['name'],(tile,tile),accent,panel),(tile,tile)))
            cache[ck]=photo;c.create_image(x,y,anchor='nw',image=photo,tags=(tag,))
            if item['id'] in a.data['favorites']:text(x+7,y+5,'★',14,'#ffffff',True,tags=(tag,))
            click(tag,lambda item=item:self.choose(item))
        self.cover_cache=cache
        for x,arrow,tag,d in [(pad-15,'‹','prev',-1),(w-pad-4,'›','next',1)]:
            text(x,top+tile//2-20,arrow,26,'#ffffff',True,tags=(tag,));click(tag,lambda d=d:self.move(d))
        y=top+tile+25
        text(pad,y,'SELECTED GAME    •    '+str(idx+1)+' / '+str(count),10,'#d4dcec',True)
        title_size=29 if h>=430 else 22
        title=text(pad,y+22,g['name'],title_size,bold=True,width=max(100,w-2*pad));bottom=c.bbox(title)[3]
        text(pad,bottom+10,(g.get('platform') or 'Switch / Switch 2')+'   •   '+g['version'],12,'#e6ebf6',True)
        if bottom+63<h:
            exists=bool(g.get('module')) and Path(g['module']).exists();built=bool(g.get('artifact')) and Path(g['artifact']).exists();text(pad,bottom+37,('Build linked • device unverified' if built else 'Local source found' if exists else 'Source missing')+'   /   '+(g['title_id'] or 'Title ID not set'),10,'#d0d8e8')


class DesktopLibrary:
    """Original desktop artwork gallery; console view remains a separate mode."""
    def __init__(self,app,parent):
        self.app=app;self.p=app.palette;self.pending=None;self.images=[]
        bg,panel,field,accent,fg,muted=self.p
        self.frame=tk.Frame(parent,bg=bg);self.frame.pack(fill='both',expand=True)
        bar=tk.Frame(self.frame,bg=bg,padx=20,pady=14);bar.pack(fill='x')
        app.label(bar,'Game library',24,bold=True).pack(side='left')
        app.button(bar,'+ Import',app.import_game,True).pack(side='right')
        app.button(bar,'Console mode',lambda:app.show('Console')).pack(side='right',padx=6)
        filters=tk.Frame(self.frame,bg=panel,padx=12,pady=8);filters.pack(fill='x',padx=20)
        self.filter_var=tk.StringVar(value='All games')
        f=ttk.Combobox(filters,state='readonly',width=15,textvariable=self.filter_var,values=('All games','Built games','Not built','Favorites'))
        f.pack(side='left');f.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        self.sort=tk.StringVar(value=app.data['library_sort'])
        order=ttk.Combobox(filters,state='readonly',width=17,textvariable=self.sort,values=ORDERS);order.pack(side='left',padx=6);order.bind('<<ComboboxSelected>>',self.change_sort)
        tk.Entry(filters,textvariable=app.search,bg=field,fg=fg,insertbackground=fg,relief='flat',width=18).pack(side='right',ipady=7)
        app.label(filters,'Search',10,True,bg=panel).pack(side='right',padx=8)
        self.summary=app.label(self.frame,'',10,True);self.summary.pack(anchor='w',padx=20,pady=8)
        region=tk.Frame(self.frame,bg=bg);region.pack(fill='both',expand=True,padx=20)
        self.canvas=tk.Canvas(region,bg=bg,highlightthickness=0);self.canvas.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(region,orient='vertical',command=self.canvas.yview);scrollbar.pack(side='right',fill='y')
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.cards=tk.Frame(self.canvas,bg=bg);self.item=self.canvas.create_window((0,0),window=self.cards,anchor='nw')
        self.cards.bind('<Configure>',lambda _:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.columns=0
        self.canvas.bind('<Configure>',self.resize)
        self.refresh()
    def resize(self,event):
        self.canvas.itemconfigure(self.item,width=event.width)
        cols=max(1,event.width//220)
        if cols!=self.columns:
            self.columns=cols;self.refresh()
    def change_sort(self,_=None):
        self.app.data['library_sort']=self.sort.get();self.app.persist();self.refresh()
    def refresh(self):
        if self.pending is not None:self.canvas.after_cancel(self.pending)
        self.pending=self.canvas.after(40,self.draw)
    def draw(self):
        self.pending=None
        if not self.canvas.winfo_exists():return
        from studio import art_image
        a=self.app;bg,panel,field,accent,fg,muted=self.p
        for w in self.cards.winfo_children():w.destroy()
        for i in range(12):self.cards.columnconfigure(i,weight=0)
        self.images=[]
        mode=self.filter_var.get()
        games=filtered_games(a.data['games'],a.data['favorites'],a.search.get(),mode=='Favorites',self.sort.get())
        if mode=='Built games':games=[g for g in games if has_build(g)]
        elif mode=='Not built':games=[g for g in games if not has_build(g)]
        total=len(a.data['games']);built=sum(has_build(g) for g in a.data['games'])
        self.summary.configure(text=f'{total} in library  ·  {built} linked builds  ·  {len(games)} shown')
        if not games:
            a.label(self.cards,'No games match. Import your own local game or link an existing build.',12,True,wraplength=480,justify='left').pack(anchor='w',pady=20);return
        cols=max(1,min(12,self.columns or 2))
        for i,g in enumerate(games):
            card=tk.Frame(self.cards,bg=panel,padx=10,pady=10);card.grid(row=i//cols,column=i%cols,sticky='nsew',padx=5,pady=5);self.cards.columnconfigure(i%cols,weight=1)
            im=art_image(g.get('cover') or g.get('icon') or '',g['name'],(192,108),accent,panel)
            photo=ImageTk.PhotoImage(rounded_cover(im,(192,108),10));self.images.append(photo)
            tk.Label(card,image=photo,bg=panel,borderwidth=0).pack(anchor='w')
            a.label(card,g['name'],12,bold=True,bg=panel,wraplength=185,justify='left').pack(anchor='w',pady=(8,2))
            a.label(card,('Built · gameplay unverified' if has_build(g) else 'Ready to configure' if g.get('module') and Path(g['module']).exists() else 'Source missing'),9,True,bg=panel,wraplength=185).pack(anchor='w')
            a.label(card,g.get('version','Auto')+'  ·  '+(g.get('platform') or 'Switch / Switch 2'),9,True,bg=panel,wraplength=185).pack(anchor='w')
            row=tk.Frame(card,bg=panel);row.pack(fill='x',pady=(8,0))
            if has_build(g):
                play=g['artifact'].lower().endswith('.app') and __import__('sys').platform=='darwin'
                a.button(row,'Play' if play else 'Open output',lambda g=g:a.open_artifact(g),True).pack(side='left')
            else:
                b=a.button(row,'Build',lambda g=g:a.select(g,True),True);b.pack(side='left')
                if not g.get('module') or not Path(g['module']).exists():b.configure(state='disabled')
            a.button(row,'Details',lambda g=g:a.edit_game(g)).pack(side='right')
            if has_build(g) and g['artifact'].lower().endswith('.ipa'):
                a.button(card,'Export to iPhone',lambda g=g:a.export_phone(g)).pack(anchor='w',pady=(5,0))
            if has_build(g) and g.get('module') and Path(g['module']).exists():
                a.button(card,'Rebuild',lambda g=g:a.select(g,True)).pack(anchor='w',pady=(5,0))
