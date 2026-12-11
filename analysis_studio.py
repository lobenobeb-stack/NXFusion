"""NXFusion original desktop UI for the independent research core."""
from pathlib import Path
import importlib.util, json, os, queue, re, shutil, subprocess, sys, threading, time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from fusioncore.__main__ import survey, diagnose

BG='#141518'; PANEL='#202226'; FIELD='#17191c'; LINE='#34373c'; TEXT='#f2f0e9'; MUTED='#a1a5ad'; GOLD='#e7d3a0'; GREEN='#a2d7ac'; RED='#f1a5a0'

class Studio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('NXFusion Studio | Independent Core'); self.geometry('1120x790'); self.minsize(910,690); self.configure(bg=BG)
        self.events=queue.Queue(); self.running=False; self.status=tk.StringVar(value='Ready'); self.stage=tk.StringVar(value='Awaiting game input'); self.last_output=None
        s=ttk.Style(self); s.theme_use('clam'); s.configure('Fusion.Horizontal.TProgressbar',background=GOLD,troughcolor=FIELD,bordercolor=LINE,lightcolor=GOLD,darkcolor=GOLD)
        header=tk.Frame(self,bg=BG,padx=24,pady=14); header.pack(fill='x'); tk.Label(header,text='NXFUSION',bg=BG,fg=TEXT,font=('Segoe UI',24,'bold')).pack(side='left'); tk.Label(header,text='  STUDIO  /  0.37 CORE PREVIEW',bg=BG,fg=MUTED,font=('Segoe UI',10,'bold')).pack(side='left',pady=(9,0)); tk.Label(header,text='INDEPENDENT CORE',bg=PANEL,fg=GOLD,padx=12,pady=7,font=('Segoe UI',9,'bold')).pack(side='right')
        main=tk.Frame(self,bg=BG,padx=24); main.pack(fill='both',expand=True); main.columnconfigure(0,weight=5,uniform='main'); main.columnconfigure(1,weight=3,uniform='main'); main.rowconfigure(1,weight=1)
        left=self.panel(main,0,0,'01  GAME INPUT','Survey an authorized extracted ExeFS module.'); right=self.panel(main,0,1,'02  TOOLCHAIN','Local capability checks');
        self.vars={k:tk.StringVar(value=v) for k,v in [('Executable',''),('Title ID',''),('Game name',''),('Update version',''),('Output directory',str(Path.home()/'Downloads'/'NXFusion-Profiles'))]}
        for key,v in self.vars.items():
            r=tk.Frame(left,bg=PANEL); r.pack(fill='x',pady=3); tk.Label(r,text=key,bg=PANEL,fg=MUTED,width=16,anchor='w',font=('Segoe UI',9)).pack(side='left'); e=tk.Entry(r,textvariable=v,bg=FIELD,fg=TEXT,insertbackground=TEXT,relief='flat',highlightthickness=1,highlightbackground=LINE,highlightcolor=GOLD,font=('Segoe UI',10)); e.pack(side='left',fill='x',expand=True,ipady=5)
            if key in ('Executable','Output directory'): self.button(r,'Browse',lambda k=key:self.pick(k)).pack(side='left',padx=(7,0))
        actions=tk.Frame(left,bg=PANEL); actions.pack(fill='x',pady=(13,0)); self.analyze=self.button(actions,'Analyze game',self.start_survey,True); self.analyze.pack(side='left'); self.build=self.button(actions,'Build IPA',self.build_info); self.build.pack(side='left',padx=8); tk.Label(actions,text='Runtime pending',bg=PANEL,fg=MUTED,font=('Segoe UI',9)).pack(side='left')
        self.checks=tk.Frame(right,bg=PANEL); self.checks.pack(fill='x'); self.check_labels={}
        for label in ('Python 3.10+','Capstone','LZ4','C++ compiler','Apple Metal SDK','NXFusion runtime'):
            r=tk.Frame(self.checks,bg=PANEL); r.pack(fill='x',pady=4); tk.Label(r,text=label,bg=PANEL,fg=TEXT,font=('Segoe UI',10)).pack(side='left'); t=tk.Label(r,text='Not checked',bg=PANEL,fg=MUTED,font=('Segoe UI',9)); t.pack(side='right'); self.check_labels[label]=t
        self.button(right,'Check tools',self.check_tools).pack(anchor='w',pady=(10,0))
        console=self.panel(main,1,0,'03  LIVE CONSOLE','Real local output • no simulated compilation logs',span=2); controls=tk.Frame(console,bg=PANEL); controls.pack(fill='x',pady=(0,7)); self.button(controls,'Analyze guest log',self.pick_log).pack(side='left'); self.button(controls,'Save console',self.save_log).pack(side='left',padx=6); self.button(controls,'Clear',self.clear_log).pack(side='left'); self.button(controls,'Open output',self.open_output).pack(side='right'); tk.Label(controls,textvariable=self.status,bg=PANEL,fg=GOLD,font=('Segoe UI',10,'bold')).pack(side='right',padx=12)
        logframe=tk.Frame(console,bg=FIELD); logframe.pack(fill='both',expand=True); self.log=tk.Text(logframe,bg='#101114',fg='#d6d8da',insertbackground=TEXT,relief='flat',wrap='word',font=('Consolas',10),padx=12,pady=10,state='disabled'); self.log.pack(side='left',fill='both',expand=True); sb=ttk.Scrollbar(logframe,command=self.log.yview); sb.pack(side='right',fill='y'); self.log.configure(yscrollcommand=sb.set); self.log.tag_configure('ok',foreground=GREEN); self.log.tag_configure('error',foreground=RED); self.log.tag_configure('info',foreground=GOLD)
        footer=tk.Frame(self,bg=BG,padx=24,pady=12); footer.pack(fill='x'); tk.Label(footer,textvariable=self.stage,bg=BG,fg=MUTED,font=('Segoe UI',10)).pack(side='left'); self.progress=ttk.Progressbar(footer,style='Fusion.Horizontal.TProgressbar',mode='indeterminate',length=200); self.progress.pack(side='right'); tk.Label(footer,text='RESEARCH  /  NOT A PLAYABLE RUNTIME',bg=BG,fg=MUTED,font=('Segoe UI',9)).pack(side='right',padx=12)
        self.write('NXFusion Studio initialized. No NX2Apple backend loaded.','ok'); self.write('Executable survey and guest-log analysis available. Native compilation and ASTC conversion are not implemented.','info'); self.check_tools(); self.after(100,self.poll); self.protocol('WM_DELETE_WINDOW',self.close)
    def panel(self,parent,row,col,title,sub,span=1):
        f=tk.Frame(parent,bg=PANEL,padx=15,pady=12,highlightthickness=1,highlightbackground=LINE); f.grid(row=row,column=col,columnspan=span,sticky='nsew',padx=(0,8) if span==1 and col==0 else (0,0),pady=(0,10)); tk.Label(f,text=title,bg=PANEL,fg=TEXT,font=('Segoe UI',11,'bold')).pack(anchor='w'); tk.Label(f,text=sub,bg=PANEL,fg=MUTED,font=('Segoe UI',9)).pack(anchor='w',pady=(1,10)); return f
    def button(self,parent,label,command,primary=False):
        return tk.Button(parent,text=label,command=command,bg=GOLD if primary else '#303238',fg='#17191c' if primary else TEXT,activebackground='#c5b17f' if primary else '#42454c',activeforeground=TEXT,relief='flat',padx=12,pady=6,font=('Segoe UI',9,'bold'),cursor='hand2')
    def pick(self,k):
        p=filedialog.askdirectory() if k=='Output directory' else filedialog.askopenfilename(title='Select extracted NSO executable')
        if p:self.vars[k].set(p)
    def write(self,msg,tag=None):
        self.log.configure(state='normal'); self.log.insert('end',f'[{time.strftime("%H:%M:%S")}] {msg}\n',tag or ()); self.log.see('end'); self.log.configure(state='disabled')
    def check_tools(self):
        checks={'Python 3.10+':sys.version_info>=(3,10),'Capstone':importlib.util.find_spec('capstone') is not None,'LZ4':importlib.util.find_spec('lz4') is not None,'C++ compiler':any(shutil.which(x) for x in ('clang++','g++','cl'))}
        for k,v in checks.items():self.check_labels[k].configure(text='Detected' if v else 'Not found',fg=GREEN if v else MUTED)
        self.check_labels['Apple Metal SDK'].configure(text='Not probed',fg=MUTED); self.check_labels['NXFusion runtime'].configure(text='Not implemented',fg=RED); self.write('Tool discovery complete (presence only; no compiler or Metal probe executed).')
    def run(self,label,fn):
        if self.running: return
        self.running=True; self.status.set('Working'); self.stage.set(label); self.analyze.configure(state='disabled'); self.progress.start(15); self.write(label,'info')
        def work():
            try:self.events.put(('done',fn()))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def start_survey(self):
        module,tid,name,ver,output=(v.get().strip() for v in self.vars.values())
        if not (module and name and output and re.fullmatch(r'[0-9A-Fa-f]{16}',tid) and re.fullmatch(r'v[0-9]+',ver)):
            messagebox.showerror('Missing information','Select an extracted main executable, enter the real 16-digit title ID, game name, v<number> update and output folder.');return
        def work():
            self.events.put(('line','Reading NSO header, validating segment ranges and hashing module.')); m=survey(Path(module)); self.events.put(('line','Build ID: '+m['build_id'])); self.events.put(('line','SHA-256: '+m['sha256'])); self.events.put(('line','File size: '+str(m['file_bytes'])+' bytes')); p=Path(output); p.mkdir(parents=True,exist_ok=True); import tempfile
            job=Path(tempfile.mkdtemp(prefix=tid.upper()+'-'+ver+'-',dir=p)); target=job/'profile-candidate.json'; target.write_text(json.dumps(dict(schema=1,title_id=tid.upper(),name=name,version=ver,main=m,compatibility='untested',device_tests=[]),indent=2)+'\n',encoding='utf-8'); return ('Survey completed: '+str(target)+'\nHeader analysis only; no gameplay validation.',str(job))
        self.run('Analyzing executable',work)
    def pick_log(self):
        if self.running:return
        p=filedialog.askopenfilename(title='Select gameapp.guest.log',filetypes=[('Log files','*.log *.txt'),('All files','*')]);
        if not p:return
        def work():
            data=diagnose(Path(p).read_text(encoding='utf-8',errors='replace'));return ('Guest log diagnosis:\n'+json.dumps(data,indent=2),None)
        self.run('Analyzing guest log',work)
    def poll(self):
        for _ in range(100):
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k=='line':self.write(v);continue
            self.running=False;self.progress.stop();self.analyze.configure(state='normal')
            if k=='done':
                msg,out=v;self.last_output=out or self.last_output;self.write(msg,'ok');self.status.set('Analysis complete');self.stage.set('Ready • results are unverified')
            else:self.write(v,'error');self.status.set('Analysis failed');self.stage.set('Review console')
        self.after(100,self.poll)
    def build_info(self):
        self.write('Build blocked: independent ARM64 runtime, NVN/NVN2 translation and IPA packaging are not implemented.','error');messagebox.showinfo('Build unavailable','The independent NXFusion engine cannot compile game IPAs yet. No third-party backend will be launched.')
    def clear_log(self):
        self.log.configure(state='normal');self.log.delete('1.0','end');self.log.configure(state='disabled')
    def save_log(self):
        p=filedialog.asksaveasfilename(defaultextension='.log',initialfile='nxfusion-studio.log');
        if p:
            try:Path(p).write_text(self.log.get('1.0','end-1c'),encoding='utf-8')
            except OSError as e:messagebox.showerror('Save error',str(e))
    def open_output(self):
        p=Path(self.last_output or self.vars['Output directory'].get());
        if not p.is_dir():messagebox.showinfo('Output','No output directory exists yet.');return
        if sys.platform=='win32':os.startfile(str(p))
        else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])
    def close(self):
        if self.running and not messagebox.askyesno('Analysis running','Close anyway? The active analysis may not finish.'):return
        self.destroy()

if __name__=='__main__':Studio().mainloop()
