"""Local Windows source-fork integration; not an independent Nintendo runtime."""
import hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from .engine import git, EngineError
from .build import BuildError, validate_ipa, dump_json

REPO='https://github.com/TIGamingTV/NXNativeWindows.git'
PIN='e327bb3384121a619985fae5c620bebf0f4a98eb'
BRANCH='nxfusion/windows-0.47'
REQUIRED=('win/build_ipa_windows.py','win/doctor.py','win/toolchain.py','scripts/build_ipa_from_nsp.py','LICENSE')

def status(root):
    root=Path(root).resolve()
    if not all((root/p).is_file() for p in REQUIRED) or not (root/'dm/host').is_dir():
        raise BuildError('Select the NXNativeWindows source checkout, not the Mac engine or NX2Apple.')
    head=git(root,'rev-parse','HEAD')
    if subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',PIN,head],capture_output=True).returncode:
        raise BuildError('Checkout does not contain reviewed Windows source revision '+PIN)
    return {'source':REPO,'base_commit':PIN,'head':head,'dirty':bool(git(root,'status','--porcelain')),'branch':git(root,'rev-parse','--abbrev-ref','HEAD'),'path':str(root)}

def setup(dest,reference=None,log=print,*,gpu_astc=False):
    import shutil
    dest=Path(dest).resolve()
    if dest.exists():raise BuildError('Destination exists; nothing overwritten.')
    if reference is not None:
        reference=Path(reference).resolve()
        if git(reference,'rev-parse',PIN+'^{commit}')!=PIN:raise BuildError('Reference does not contain the reviewed Windows revision')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.nxw-',dir=dest.parent))
    try:
        git(temp,'init',log=log);git(temp,'config','core.autocrlf','false');git(temp,'remote','add','upstream',REPO)
        log('[Windows source] Fetching pinned revision '+PIN)
        git(temp,'-c','http.version=HTTP/1.1','fetch','--depth=1',str(reference) if reference else 'upstream',PIN,log=log)
        if git(temp,'rev-parse','FETCH_HEAD')!=PIN:raise BuildError('Unexpected fetched revision')
        git(temp,'checkout','-b',BRANCH,'FETCH_HEAD',log=log)
        result=status(temp)
        if result['head']!=PIN or result['dirty']:raise BuildError('Checkout integrity failed')
        if gpu_astc:
            from .nvn_gpu_patch import install
            install(temp)
            log('[Windows source] Reviewed GPU texture hook installed; runtime CPU fallback retained.')
        if dest.exists():raise BuildError('Destination appeared during setup; refusing to overwrite')
        temp.rename(dest);log('[Windows source] Ready. Original license retained.')
        return status(dest)
    finally:
        if temp.exists():shutil.rmtree(temp)

def profiles(root):
    root=Path(root).resolve();info=status(root);entries=[]
    for f in sorted((root/'dm/games').glob('*/game.tsv')):
        if not re.fullmatch(r'[0-9A-Fa-f]{16}',f.parent.name):continue
        row={'id':f.parent.name.upper(),'name':f.parent.name.upper(),'versions':[],'builds':[],'device_verified':False}
        for line in f.read_text(encoding='utf-8',errors='replace').splitlines():
            a=line.split('\t')
            if len(a)<2:continue
            if a[0]=='name':row['name']=a[1]
            if a[0]=='build' and re.fullmatch(r'v\d+',a[1]):
                row['versions'].append(a[1]);row['builds'].append(a[1:])
        row['versions']=sorted(set(row['versions']),key=lambda v:int(v[1:]))
        entries.append(row)
    return {'engine':info,'profile_count':len(entries),'profiles':entries,'note':'Catalog of source profiles, not a list of verified playable games.'}

def profile_state(root,title,version):
    match=next((r for r in profiles(root)['profiles'] if r['id']==title.upper()),None)
    return 'exact_version_listed' if match and version in match['versions'] else 'other_version_listed' if match else 'no_profile'

def env_for(workers=1):
    if not isinstance(workers,int) or not 1<=workers<=8:raise BuildError('Workers must be 1–8')
    # Strip unsafe legacy settings and external Python import overrides. Toolchain
    # locations configured by the user in win/toolchain.json remain available.
    blocked={'ALLOW_DAMAGED','ALLOW_SHADER_REGRESSIONS','ALLOW_OTHER_METAL','NO_HEAP_CHECK','PROVISIONAL','SURVEY_ONLY','PYTHONPATH','PYTHONHOME','ROMFS','OUT_IPA','WORK_DIR','BUILD_ROOT','PROFILE_OUT','TITLE_ID','PACKAGE','PLATFORM','NSP_DIR','PROD_KEYS','NXW_SPLIT_DATA','NXW_ENTITLEMENTS','PREPARE_XCODE','SEEN_SHADERS','NVN_RUNTIME','EXEFS_PATCHES','ROMFS_OVERLAY','ENV_FILE','PROGRAM_INDEX','BUNDLE_ID','APP_NAME','KEEP_EXTRACTED','NXW_AUTO_SDK_CUTS','NXW_MOD_CUTS','NXW_MODS_DIR','NXW_MODS_ROMFS'}
    env={k:v for k,v in os.environ.items() if k.upper() not in blocked and not k.upper().startswith('DM_')}
    env.update(PYTHONUNBUFFERED='1',PYTHONUTF8='1',J=str(workers),NXW_SPLIT_DATA='0',NXW_ENTITLEMENTS='0')
    return env

def run_stream(cmd,root,env,emit):
    with subprocess.Popen([str(x) for x in cmd],cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace') as p:
        for line in p.stdout:emit(line.rstrip())
        return p.wait()

def doctor(root,log=print,workers=1):
    root=Path(root).resolve();status(root)
    return run_stream([sys.executable,'-u',root/'win/doctor.py'],root,env_for(workers),log)

def integrity_line(total, read, files, seconds):
    if total and read <= total:
        rate=read / (1024**2 * max(seconds, .001))
        return f'[Integrity] {read}/{total} bytes | Checking input | {rate:.1f} MiB/s'
    return f'[Integrity] Read {read/1024**3:.2f} GiB, {files} completed files, {seconds:.0f}s'


def input_fingerprint(source, progress=None):
    """Hash the actual bytes and relative paths, not timestamps alone.
    Never follow directory links or special files. Read only the input tree.
    """
    import stat
    import time
    source=Path(source).resolve();h=hashlib.sha256();count=0;total=0
    started=time.monotonic();last=started
    def feed(path,relative):
        nonlocal count,total,last
        if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
            raise BuildError('Input contains a symbolic link or non-regular file: '+relative)
        before=path.stat();fh=hashlib.sha256();size=0
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(4*1024*1024),b''):
                fh.update(chunk);size+=len(chunk)
                now=time.monotonic()
                if progress is not None and now-last>=5:
                    progress(total+size,count,now-started)
                    last=now
        after=path.stat()
        if size!=before.st_size or (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
            raise BuildError('Input changed while hashing: '+relative)
        name=relative.encode('utf-8');h.update(len(name).to_bytes(8,'little'));h.update(name);h.update(size.to_bytes(8,'little'));h.update(fh.digest());count+=1;total+=size
    if source.is_file():feed(source,source.name)
    elif source.is_dir():
        def walk_error(exc):raise BuildError(f"Cannot read input directory: {exc}")
        for folder,dirs,files in os.walk(source,followlinks=False,onerror=walk_error):
            dirs.sort();files.sort();base=Path(folder)
            for d in dirs:
                q=base/d
                if q.is_symlink() or (hasattr(q,'is_junction') and q.is_junction()):raise BuildError('Linked input directories are not supported: '+str(q.relative_to(source)))
            for f in files:feed(base/f,(base/f).relative_to(source).as_posix())
    else:raise BuildError('Input not found')
    if progress is not None:progress(total,count,time.monotonic()-started)
    return {'sha256':h.hexdigest(),'file_count':count,'bytes':total}

def cache_path(out,source,title,version,info,manifest,job,toolchain=None,keys=False):
    # Never share cache across dirty checkouts; uncommitted source may differ.
    if info['dirty'] or keys:return job/'work'
    path_id=hashlib.sha256(str(source).encode('utf-8')).hexdigest()[:12]
    suffix=''
    if toolchain:
        suffix='-'+hashlib.sha256(json.dumps(toolchain,sort_keys=True).encode('utf-8')).hexdigest()[:16]
    return out/'work-cache'/f'{title}-{version}-{info["head"][:12]}-{path_id}-{manifest["sha256"][:24]}{suffix}' 

def verify_gpu_setting(ipa):
    """Check the bundled setting rather than assuming the driver copied it."""
    import plistlib, zipfile
    with zipfile.ZipFile(ipa) as z:
        files=[i for i in z.infolist() if re.fullmatch(r'Payload/[^/]+\.app/dm/env\.txt',i.filename)]
        if len(files)!=1 or files[0].file_size>65536:
            raise BuildError('GPU texture setting missing or ambiguous in IPA')
        content=z.read(files[0]).decode('utf-8')
        values=[]
        for line in content.splitlines():
            key,sep,value=line.partition('#')[0].partition('=')
            if sep and key.strip()=='DM_FUSION_GPU_ASTC':
                values.append(value.strip())
        if values!=['1']:
            raise BuildError('GPU texture setting missing or conflicting in IPA')
        # The pinned Windows builder statically links the renderer into the
        # primary iOS executable. Check both retained C strings, not merely
        # the environment file. This is linkage evidence, not execution proof.
        app=files[0].filename.rsplit('/dm/env.txt',1)[0]
        info=z.getinfo(app+'/Info.plist')
        if info.file_size>1024*1024:
            raise BuildError('Oversized GPU package metadata')
        exe=plistlib.loads(z.read(info)).get('CFBundleExecutable')
        if not isinstance(exe,str) or not re.fullmatch(r'[^/\\:]+',exe) or exe in ('.','..'):
            raise BuildError('Invalid GPU package executable')
        markers={b'DM_FUSION_GPU_ASTC\0',b'NXFusion ASTC pipeline unavailable:'}
        overlap=max(map(len,markers))-1
        tail=b''
        with z.open(app+'/'+exe) as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):
                data=tail+chunk
                markers={marker for marker in markers if marker not in data}
                tail=data[-overlap:]
        if markers:
            raise BuildError('GPU renderer markers missing from executable; stale or unpatched build rejected')


def build(root,source,title,version,out,keys=None,workers=1,experimental=False,log=print,*,gpu_astc=None):
    root=Path(root).resolve();source=Path(source).resolve();out=Path(out).resolve()
    if sys.platform!='win32':raise BuildError('This local build route targets Windows; use the Mac fork on Apple Silicon.')
    if not re.fullmatch(r'[0-9A-Fa-f]{16}',title) or not re.fullmatch(r'v\d+',version):raise BuildError('Enter actual title ID and version')
    title=title.upper()
    if not (source.is_dir() or (source.is_file() and source.suffix.lower()=='.nup')):raise BuildError('Use a game package/dump folder or NUP file; not a raw executable or ZIP.')
    if keys is not None and not Path(keys).is_file():raise BuildError('Local key file does not exist')
    if source.is_dir() and (source/'extract').is_dir():raise BuildError('Select the original game package or NUP, not a bare extraction work folder.')
    if source.is_dir() and out.is_relative_to(source):raise BuildError('Choose an output directory outside the game input folder.')
    info=status(root);state=profile_state(root,title,version)
    out.mkdir(parents=True,exist_ok=True);job=Path(tempfile.mkdtemp(prefix='windows-'+title+'-',dir=out));ipa=job/'game.ipa'
    report={'schema':1,'engine':info,'title_id':title,'version':version,'profile_status':state,'experimental_allowed':bool(experimental),'playable_verified':False,'status':'started','workers':workers}
    from .renderer_audit import audit
    report['renderer_source']=audit(root)
    reviewed_gpu=report['renderer_source'].get('opt_in_gpu_hook_source_present',False)
    enable_gpu=reviewed_gpu if gpu_astc is None else bool(gpu_astc)
    report['gpu_texture']={'requested':enable_gpu,'hook_verified':reviewed_gpu,
                           'bundled_setting_verified':False,'linked_marker_verified':False,'device_execution_verified':False}
    env=env_for(workers)
    # Stable work cache per source, version and runtime revision.
    # Prevent concurrent writes to the same build cache.
    cache=None;lock=None
    locked=False
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(line):
            if keys:line=line.replace(str(Path(keys).resolve()),'<local key file>')
            f.write(line+'\n');f.flush();log(line)
        try:
            emit('[Backend] Local Windows source fork; no cloud or NX2Apple application.')
            emit('[Profile] '+state+'; listed does not mean playable')
            emit('[Renderer] '+report['renderer_source']['status']+'; CPU fallback source audit only, not device validation')
            from .game_compat import audit as game_audit
            report['game_input_audit']=game_audit(root,source,title,version)
            for warning in report['game_input_audit']['warnings']:emit('[Game compatibility] '+warning)
            if report['game_input_audit']['blockers']:raise BuildError('; '.join(report['game_input_audit']['blockers']))
            emit('[Game compatibility] '+report['game_input_audit']['status'])
            if state!='exact_version_listed' and not experimental:raise BuildError('Version not explicitly listed in this runtime. Enable experimental build only if you accept an untested profile.')
            if enable_gpu and not reviewed_gpu:
                raise BuildError('GPU texture mode requires the reviewed source hook; prepare a GPU-enabled Windows checkout')
            emit('[Preflight] Checking native Windows dependencies')
            if doctor(root,emit,workers):raise BuildError('Windows dependency check failed; review build.log')
            from .windows_preflight import preflight
            pf_job,pf=preflight(root,job,emit,workers)
            report['toolchain_preflight']={'status':pf['status'],'report':str(pf_job/'preflight.json'),'fusion_astc_shader':pf.get('fusion_astc_shader',{'status':'not_checked'})}
            if pf['status']!='toolchain_preflight_passed':raise BuildError('Compiler/SDK/Metal preflight failed; review preflight.json')
            emit('[Integrity] Hashing game inputs for safe cache reuse (large games may take time).')
            manifest=input_fingerprint(source);report['input_manifest']=manifest
            toolchain=pf.get('tools')
            if toolchain:
                # Include configuration content and selected executable metadata.
                # Not a cryptographic fingerprint of the entire SDK.
                toolchain=dict(toolchain)
                cfg=root/'win'/'toolchain.json'
                if cfg.is_file():toolchain['config_sha256']=hashlib.sha256(cfg.read_bytes()).hexdigest()
                toolchain['tool_stats']={k:[Path(v).stat().st_size,Path(v).stat().st_mtime_ns] for k,v in toolchain.items() if k in ('clang','linker','metal','metallib') and Path(v).is_file()}
            cache=cache_path(out,source,title,version,info,manifest,job,toolchain,keys is not None).resolve()
            if enable_gpu:
                # Never reuse stock or differently patched runtime objects.
                cache=job/'work'
            lock=cache/'.nxfusion-build-lock'
            report['cache_policy']='isolated_gpu_build' if enable_gpu else 'isolated_dirty_engine' if info['dirty'] else 'isolated_keyed_input' if keys is not None else 'content_addressed'
            lock.parent.mkdir(parents=True,exist_ok=True)
            try:lock.mkdir()
            except FileExistsError:raise BuildError('Build cache locked by another build or interrupted run; inspect before removing the lock') from None
            locked=True
            cmd=[sys.executable,'-u',root/'win/build_ipa_windows.py',source,'--title-id',title,'--package',version,'--platform','ios','--progress','lines','--no-split-data','-o',ipa]
            cmd+=['--work-dir',cache]
            if keys:cmd+=['-k',Path(keys).resolve()]
            if enable_gpu:
                setting=job/'gpu-texture.env'
                setting.write_text('DM_FUSION_GPU_ASTC=1\n',encoding='ascii')
                cmd+=['--env-file',setting]
                emit('[Renderer] GPU texture conversion requested; native BC and CPU fallback remain available.')
            # For a known profile of another version, let the runtime derive the
            # profile rather than force replacement. For a wholly unknown title,
            # allow the documented provisional path only after explicit opt-in.
            if state=='no_profile':cmd+=['--provisional']
            emit('[Compile] Starting real Windows source driver')
            code=run_stream(cmd,root,env,emit);report['exit_code']=code
            if code or not ipa.is_file():raise BuildError(f'Windows driver returned {code}; no validated IPA')
            emit('[Integrity] Rechecking input content before accepting the IPA.')
            if input_fingerprint(source)!=manifest:raise BuildError('Game input changed during compilation; output is not accepted.')
            from .game_compat import module_check
            registered=(report['game_input_audit']['profile'] or {}).get('builds',{}).get(version,{}).get('modules',{})
            exefs=cache/'extract'/version/'ExeFS'
            report['extracted_module_checks']=module_check(exefs,registered) if registered and exefs.is_dir() else []
            if any(x['status']!='match' for x in report['extracted_module_checks']):raise BuildError('Extracted modules do not match registered profile; output not accepted.')
            report['ipa']=validate_ipa(ipa)
            if enable_gpu:
                after=audit(root)
                if (not after.get('opt_in_gpu_hook_source_present') or
                        after.get('files')!=report['renderer_source'].get('files')):
                    raise BuildError('Reviewed renderer changed during compilation; GPU output not accepted')
                verify_gpu_setting(ipa)
                report['gpu_texture']['bundled_setting_verified']=True
                report['gpu_texture']['linked_marker_verified']=True
            report['status']='ipa_structurally_valid'
            from .artwork import export_build_icon
            report['library_icon']=export_build_icon(job,cache,version)
            emit('[Output] IPA structure passed; signing and device gameplay remain unverified.')
        except Exception as exc:
            report['status']='failed';report['error']=str(exc);emit('[ERROR] '+str(exc));raise BuildError(f'{exc}. Report: {job}') from exc
        finally:
            if locked:lock.rmdir()
            dump_json(job/'build-report.json',report)
    return job
