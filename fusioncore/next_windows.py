"""NXFusion: pinned registered-profile Windows backend. No game download."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from contextlib import contextmanager
from .build import BuildError, validate_ipa, dump_json
from .engine import git
from .release import NAME, VERSION
from .nup_stream import checkpoint_path
from .auto_input import detect
from . import package_identity, mac_reliability as reliability
from .game_compat import profile, audit, module_check, npdm_id
from .windows_build import env_for, input_fingerprint, run_stream, integrity_line

REPO = 'https://github.com/LNPANDY/NX2Apple.git'
# NX2Apple PR 1901, reviewed patch queue and successful upstream CI; not yet a merged release.
PIN = '8194fbd4cb09433612ca48b576b3407fcaf6502e'
UPSTREAM = 'deeec402621afe71da9770e8b51f3efbd8186f18'
PREVIOUS_PIN = '1ea228dcc56cdb562c116db4017e73fc51cd1950'
CANDIDATE_REF = 'refs/pull/1901/head'
PACKAGE_SUFFIXES = {'.nsp','.xci','.nsz','.xcz'}
CHIPS = ('auto', 'a13', 'a14', 'a15', 'a16', 'a17-pro', 'a18', 'a19', 'a20', 'm1-plus')
LEGACY = {'a14', 'a15', 'a16'}
PACKAGES = ['lz4', 'capstone>=5,<6', 'fonttools', 'nsz', 'zbic', 'backports.zstd', 'zstandard', 'Pillow', 'unicorn', 'PySide6>=6.5']

DRIVER = r'''
import sys, runpy
from pathlib import Path
hook, checkpoint = sys.argv[1:3]
del sys.argv[1:3]
from nspb_qt.win import driver
if not Path(driver.__file__).resolve().is_relative_to(Path.cwd().resolve()):
    raise RuntimeError('Unexpected driver location')
original = driver.patch
def patch(mod, repo, *args, **kw):
    result = original(mod, repo, *args, **kw)
    if checkpoint:
        runpy.run_path(hook)["install"](mod.pack_nup, checkpoint)
    parallel = mod.proc_group.run_parallel
    def serial(items, jobs, *a, **k):
        return parallel(items, 1, *a, **k)
    mod.proc_group.run_parallel = serial
    print('NXFusion: serial module scheduling enabled', flush=True)
    return result
driver.patch = patch
raise SystemExit(driver.main(sys.argv[1:]))
'''


def locations(base):
    slot = Path(base).resolve()/'upstream-runtimes'/('fusion076-'+PIN[:12])
    return slot, slot/'adapter', slot/'venv'/'Scripts/python.exe'


def environment(slot, checkout, python):
    env = env_for(1)
    for k in list(env):
        if k.upper().startswith(('NSPB_', 'NXW_', 'DMSH_')) or k.upper() in {'XLATE','XLATE_DIR','SPIRV_CROSS','NSZ_PYTHON','PYTHONHOME','PYTHONPATH'}:
            env.pop(k, None)
    env.update(NSPB_REPO=str(checkout/'engine'), NSPB_TOOLCHAIN_JSON=str(slot/'toolchain.json'),
               PYTHONFAULTHANDLER='1', PYTHONUTF8='1', PYTHONUNBUFFERED='1', DM_REWRITE_J='1', J='1')
    env['PATH'] = str(python.parent)+os.pathsep+env.get('PATH','')
    return env


@contextmanager
def lock(slot):
    # Windows releases this lock even if the GUI crashes. All v0.75 actions share it.
    import msvcrt
    slot.mkdir(parents=True, exist_ok=True)
    with (slot/'build.lock').open('a+b') as f:
        if not f.seek(0,2): f.write(b'0'); f.flush()
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as e: raise BuildError('Another NXFusion setup/build is active.') from e
        try: yield
        finally: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def checked(cmd, cwd, env, log):
    code = run_stream(cmd, cwd, env, log)
    if code: raise BuildError(f'Tool exited {code}; see build log.')


def configure(base, key, directory):
    if key not in ('ios_sdk','metal_dir'): raise BuildError('Unknown tool configuration')
    path = Path(directory).resolve(strict=True)
    if key=='ios_sdk' and not any((path/n).is_file() for n in ('SDKSettings.json','SDKSettings.plist')):
        raise BuildError('Choose the authorized iPhoneOS SDK folder itself.')
    if key=='metal_dir' and not any(all((path/sub/n).is_file() for n in ('metal.exe','metallib.exe')) for sub in ('','bin','ios/bin')):
        raise BuildError('Choose the Apple Metal tools root or bin folder.')
    slot, _, _ = locations(base)
    with lock(slot):
        config=slot/'toolchain.json'
        data=json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
        if not isinstance(data,dict): raise BuildError('Invalid tool configuration')
        data[key]=str(path)
        tmp=config.with_suffix('.tmp'); dump_json(tmp,data); os.replace(tmp,config)
    return path


def verify(checkout):
    if git(checkout,'rev-parse','HEAD') != PIN or git(checkout,'status','--porcelain','--untracked-files=no'):
        raise BuildError('Updated adapter revision changed. Use a clean isolated checkout; no overwrite.')
    if (checkout/'.upstream-ref').read_text(encoding='utf-8').strip()!=UPSTREAM:
        raise BuildError('Unexpected upstream engine pin')
    root=checkout/'engine'
    if not (root/'scripts/build_ipa_from_nsp.py').is_file(): raise BuildError('Engine sync incomplete')
    if subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',UPSTREAM,'HEAD'],capture_output=True).returncode:
        raise BuildError('Synchronized engine does not contain the expected upstream revision')
    if git(root,'status','--porcelain','--untracked-files=no'):
        raise BuildError('Synchronized engine contains tracked local changes; preserve them separately.')
    # Fail rather than silently selecting the older profile catalog.
    p=profile(root,'040091C0232EE000')
    if not p or p['builds'].get('v262144',{}).get('modules',{}).get('main')!='d6c415c3d1ff71490b10784f46ec5c2a':
        raise BuildError('Engine sync did not install the reviewed Persona 3 Reload profile.')
    return root


def inherit_tool_config(base, slot, log):
    # Copy only verified local tool paths, never SDK binaries or previous engine/cache.
    from .tool_setup import verify_folder
    previous=Path(base).resolve()/'upstream-runtimes'/('fusion075-'+PREVIOUS_PIN[:12])/'toolchain.json'
    dest=slot/'toolchain.json'
    if dest.exists() or not previous.is_file(): return
    try:
        old=json.loads(previous.read_text(encoding='utf-8')); values={}
        if not isinstance(old,dict): return
        for k in ('ios_sdk','metal_dir'):
            if k in old:
                try: values[k]=str(verify_folder(k,old[k]))
                except (OSError,ValueError,TypeError,BuildError): log('[Setup] Previous '+k+' path unavailable; using tool discovery.')
        if values:
            tmp=dest.with_suffix('.migrate-tmp');dump_json(tmp,values);os.replace(tmp,dest)
            log('[Setup] Reused verified SDK/Metal configuration from v0.75.')
    except (OSError,ValueError,TypeError): log('[Setup] Previous tool configuration unreadable; using tool discovery.')


def package_input(source):
    source=Path(source)
    if source.is_file(): return source.suffix.lower() in PACKAGE_SUFFIXES
    if not source.is_dir(): return False
    entries=any(package_identity.input_files(source, PACKAGE_SUFFIXES))
    if entries and ((source/'base').exists() or any(package_identity.input_files(source, {'.nup'}))):
        raise BuildError('Select one package source, not a folder mixing NUP/dump and NSP/XCI formats.')
    return bool(entries)


def check_nup_modules(source,title,version,p):
    from .nup_input import Nup
    expected=p['builds'][version]['modules']
    if 'main' not in expected: raise BuildError('Registered profile has no main build ID.')
    with Nup(source) as n: actual=n.inspect(title,version)['modules']
    checks=[{'module':name,'expected':bid,'actual':actual.get(name),'status':'match' if actual.get(name)==bid else 'mismatch'} for name,bid in sorted(expected.items())]
    if any(c['status']!='match' for c in checks): raise BuildError('NUP executable build IDs differ from the registered profile; choose the matching game update.')
    return checks


def prepare(base, log=print):
    """Called under slot lock. Existing v0.74 engine is never touched."""
    slot, checkout, python = locations(base)
    slot.mkdir(parents=True,exist_ok=True)
    inherit_tool_config(base,slot,log)
    env=environment(slot,checkout,python)
    if not checkout.exists():
        import shutil
        temp=Path(tempfile.mkdtemp(prefix='.adapter-',dir=slot))
        try:
            git(temp,'init',log=log);git(temp,'config','core.autocrlf','false');git(temp,'remote','add','origin',REPO)
            try:
                git(temp,'fetch','--depth=1','--no-tags',REPO,PIN,log=log)
            except Exception:
                # GitHub can expose unmerged commits through the PR ref only. Never follow a moving ref.
                git(temp,'fetch','--depth=1','--no-tags',REPO,CANDIDATE_REF,log=log)
            if git(temp,'rev-parse','FETCH_HEAD')!=PIN: raise BuildError('Wrong fetched adapter revision')
            git(temp,'checkout','--detach',PIN,log=log)
            temp.rename(checkout)
        finally:
            if temp.exists():shutil.rmtree(temp)
    if git(checkout,'rev-parse','HEAD')!=PIN or git(checkout,'status','--porcelain','--untracked-files=no'):
        raise BuildError('Updated adapter contains unexpected tracked changes')
    from .dependencies import ensure
    ensure(python, slot/'dependencies-v1.json', {'adapter': PIN, 'packages': PACKAGES}, env, checked, log)
    checked([python,checkout/'tools/engine.py','sync'],checkout,env,log)
    root=verify(checkout)
    return slot,checkout,python,root,env


def preflight(checkout, python, env, log):
    # The user supplies Apple SDK and Metal tools. No automatic SDK download.
    cwd=checkout/'frontend-qt'
    installer="""from nspb_qt.win import fetch, toolchain as tc
rows={r.id:r for r in tc.check_all(deep=False)}
for name,fn in [('llvm',fetch.install_llvm),('dotnet',fetch.install_dotnet),('zstd',fetch.install_zstd)]:
    if name not in rows or not rows[name].ok: fn(log=lambda s: print(s,flush=True))
"""
    checked([python,'-c',installer],cwd,env,log)
    result=subprocess.run([str(python),'-m','nspb_qt.win.doctor','--json'],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8',errors='replace',stdin=subprocess.DEVNULL,timeout=1200)
    log(result.stdout);log(result.stderr)
    try: rows=json.loads(result.stdout)
    except ValueError as e: raise BuildError('Invalid Windows doctor report') from e
    validate_probes(rows,result.returncode)
    return rows


def validate_probes(rows, rc):
    if not isinstance(rows,list) or any(not isinstance(r,dict) or not isinstance(r.get('id'),str) for r in rows):raise BuildError('Invalid doctor report')
    ids={r['id']:r for r in rows}
    if len(ids)!=len(rows):raise BuildError('Duplicate doctor rows')
    failures=[r['id'] for r in rows if r.get('required') and r.get('state')!='ok']
    failures += [p for p in ('probe_compile','probe_link','probe_metal') if ids.get(p,{}).get('state')!='ok']
    if rc or failures:raise BuildError('Windows toolchain failed: '+', '.join(dict.fromkeys(failures))+'; configure SDK/Metal and inspect the log.')


def select_profile(d, p, *, allow_experimental=False, chip='auto'):
    title=d['title']; versions=d['versions']
    if not re.fullmatch(r'(0100|0400)[0-9A-F]{12}',title):
        raise BuildError('Unsupported title family: '+title)
    eligible=[v for v in versions if p and v in p['builds']]
    if eligible:
        return p['recommended'] if p['recommended'] in eligible else eligible[0]
    detail=(f"Game {title}; input versions: {', '.join(versions)}; registered versions: "
            +(', '.join(p['builds']) if p and p['builds'] else 'none in this engine'))
    if not allow_experimental:
        raise BuildError(detail+'. A matching registered profile is required for Build IPA.')
    if chip in LEGACY or chip=='a13':
        raise BuildError(detail+'. Older-device builds still require an exact registered game/version.')
    return d['version']


def choose_version(root, source, title='', version='auto', *, allow_experimental=False, chip='auto', log=print):
    d=detect(source,title,version)
    log(f"[Input] Detected title {d['title']}; complete versions: {', '.join(d['versions'])}")
    p=profile(root,d['title'])
    v=select_profile(d,p,allow_experimental=allow_experimental,chip=chip)
    return d,p,v


def verify_built_modules(root, cache, title, version, p, experimental):
    exefs=cache/'extract'/version/'ExeFS'
    if not (exefs/'main.npdm').is_file() or npdm_id(exefs/'main.npdm')!=title:
        raise BuildError('Extracted program identity not verified; refusing to accept IPA.')
    if experimental:
        p=profile(cache/'generated-profile-root',title)  # generated profiles use a separate directory
    if not p or version not in p['builds']:
        raise BuildError('Built profile does not register the actual requested version.')
    expected=p['builds'][version]['modules']
    if 'main' not in expected:
        raise BuildError('Built profile is missing the main module identity.')
    checks=module_check(exefs,expected)
    if any(c['status']!='match' for c in checks):
        raise BuildError('Extracted module build IDs do not match the selected profile.')
    return checks


def device_policy(root, title, chip):
    if chip not in CHIPS: raise BuildError('Unknown target chip')
    if chip=='a13': raise BuildError('A13 / iPhone 11 not enabled: this backend targets iOS 26 / Metal 4; GPU family 6 needs separate renderer and CPU validation.')
    if chip in LEGACY:
        if not title.startswith('0100'):raise BuildError('Older-device beta permits registered Switch 1 games only.')
        src=root/'dm/gfx/nvn/nvn_mtl.m'
        text=src.read_text(encoding='utf-8',errors='replace') if src.is_file() else ''
        if not all(k in text for k in ('supportsBCTextureCompression','DM_NO_BC_ASTC')):
            raise BuildError('Expected GPU BC-to-ASTC fallback source not detected.')
    return {'chip':chip,'legacy_beta':chip in LEGACY,'cpu_target':'backend default (apple-m1); device label is not a compiler override','gameplay_verified':False}


def verify_bundle(result,title):
    bundle=result.get('bundle_id')
    if not isinstance(bundle,str) or not bundle.lower().endswith('.'+title.lower()):
        raise BuildError('IPA bundle identifier does not match selected title; output remains pending.')


def catalog(root):
    entries=[]
    for f in sorted((root/'dm/games').glob('*/game.tsv')):
        if re.fullmatch(r'[0-9A-F]{16}',f.parent.name):
            p=profile(root,f.parent.name)
            entries.append({'title_id':p['id'],'name':p['name'],'versions':list(p['builds']),'gameplay_verified':False})
    return entries


def memory_status(warn=None):
    import ctypes
    from ctypes import wintypes as W
    class Info(ctypes.Structure):
        _fields_=[('cb',W.DWORD)]+[(n,ctypes.c_size_t) for n in ('CommitTotal','CommitLimit','CommitPeak','PhysicalTotal','PhysicalAvailable','SystemCache','KernelTotal','KernelPaged','KernelNonpaged','PageSize')]+[(n,W.DWORD) for n in ('HandleCount','ProcessCount','ThreadCount')]
    info=Info();info.cb=ctypes.sizeof(info)
    fn=ctypes.WinDLL('psapi',use_last_error=True).GetPerformanceInfo
    fn.argtypes=[ctypes.POINTER(Info),W.DWORD];fn.restype=W.BOOL
    if not fn(ctypes.byref(info),info.cb):raise ctypes.WinError(ctypes.get_last_error())
    scale=info.PageSize/(1024**3)
    if warn and info.PhysicalAvailable*scale < .5:
        warn()
    return f'Commit {info.CommitTotal*scale:.2f}/{info.CommitLimit*scale:.2f} GiB, free RAM {info.PhysicalAvailable*scale:.2f} GiB'


def build(base, source, title, version, out, chip='auto', log=print, *, keys=None, allow_experimental=False):
    if sys.platform!='win32':raise BuildError('Updated Windows backend requires Windows.')
    if allow_experimental:raise BuildError('The registered-profile build route does not generate provisional profiles.')
    source=Path(source).resolve(strict=True);out=Path(out).resolve()
    if package_input(source):source=package_identity.package_folder(source)
    if source.is_dir() and out.is_relative_to(source):raise BuildError('Output must be outside game input.')
    if chip=='a13':device_policy(Path('.'),'0100000000000000',chip)
    out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix=NAME+'-Windows-',dir=out));ipa=job/'game.pending.ipa'; final_ipa=job/'game.ipa'
    report={'schema':1,'status':'started','builder_version':VERSION,'adapter_pin':PIN,'upstream_pin':UPSTREAM,'adapter_channel':'reviewed_unmerged_pr_1901','playable_verified':False}
    cache=None;shared_cache=False
    with (job/'build.log').open('w',encoding='utf-8',buffering=1) as f:
        mutex=threading.Lock()
        def emit(s):
            with mutex:f.write(str(s)+'\n');f.flush();log(str(s))
        phase=['Starting build',time.monotonic()]
        stop=threading.Event()
        def stage(label):
            phase[:]=[label,time.monotonic()]
            emit('[Phase] '+label)
        def hash_progress(bytes_read,files,seconds):
            emit(integrity_line(input_size,bytes_read,files,seconds))
        def telemetry():
            warned=False
            def warn():
                nonlocal warned
                if not warned:
                    emit('[Warning] Less than 512 MiB RAM available. Close unused apps to reduce paging. Check the byte count before stopping a build.')
                    warned=True
            while not stop.wait(15):
                label,started=phase
                try:mem=memory_status(warn)
                except Exception as e:mem='memory unavailable'
                emit(f'[Heartbeat] {label} · {time.monotonic()-started:.0f}s · {mem} (worker active, not proof of progress)')
        thread=threading.Thread(target=telemetry,daemon=True);thread.start()
        try:
            emit('[Job] '+str(job))
            stage('Checking engine and build lock')
            slot,_,_=locations(base)
            with lock(slot):
                slot,checkout,python,root,env=prepare(base,emit)
                report['engine_head']=git(root,'rev-parse','HEAD')
                stage('Reading game identity and version metadata')
                if package_input(source):
                    if not keys or not Path(keys).is_file():raise BuildError('Select your authorized local key file for this package.')
                    stage('Compiler, linker and Metal preflight')
                    report['toolchain']=preflight(checkout,python,env,emit)
                    stage('Reading game identity and version metadata')
                    d=package_identity.identify(root,python,env,source,keys,title,version,checkout=checkout,log=emit)
                    source=d['source'];title=d['title'];p=profile(root,title)
                    version=select_profile(d,p,chip=chip)
                    report.update(title_id=title,input_versions=d['versions'])
                    emit(f'[Input] Detected package title {title}; selected registered version {version}')
                else:
                    d=detect(source,title,version)
                    source=d['source'];title=d['title']
                    report.update(title_id=title,input_versions=d['versions'])
                    emit(f"[Input] Detected title {title}; complete versions: {', '.join(d['versions'])}")
                    p=profile(root,title)
                    version=select_profile(d,p,allow_experimental=allow_experimental,chip=chip)
                    stage('Validating game profile and input')
                    rec=audit(root,source,title,version,allow_provisional=allow_experimental and chip not in LEGACY and chip!='a13')
                    if rec['blockers']:raise BuildError('; '.join(rec['blockers']))
                    for w in rec['warnings']:emit('[Profile] '+w)
                    if source.suffix.lower()=='.nup':
                        stage('Checking NUP executable build IDs against registered profile')
                        report['input_module_checks']=check_nup_modules(source,title,version,p)
                        emit('[Profile] All registered NUP module build IDs match.')
                experimental=not p or version not in p['builds']
                if experimental:raise BuildError('Exact registered game and update required.')
                report.update(title_id=title,version=version,device=device_policy(root,title,chip),profile_status='experimental_unverified' if experimental else 'registered_version_not_device_verified')
                emit(f'[Profile] {p["name"] if p else title} {version} · {chip}')
                if title=='040091C0232EE000':
                    note='Upstream documents an unresolved iPhone-sized memory reservation and no completed iOS game build for this title. A registered profile is not a verified iPhone port.'
                    report['known_ios_blockers']=[note];emit('[Compatibility] '+note)
                emit('[Profile] Registered build; device gameplay not established.')
                stage('Compiler, linker and Metal preflight')
                if 'toolchain' not in report:report['toolchain']=preflight(checkout,python,env,emit)
                stage('Hashing game input for safe cache reuse')
                input_size=source.stat().st_size if source.is_file() else None
                manifest=input_fingerprint(source,progress=hash_progress);report['input_manifest']=manifest
                emit('[Integrity] Initial input hash complete')
                # Cache is isolated by actual engine, input and explicit device selection.
                # Keyed package builds use a private job cache, avoiding key-derived cache identity.
                report['storage']={'output':reliability.storage_check(job,manifest['bytes'],emit),
                                   'work':reliability.storage_check(slot,manifest['bytes'],emit)}
                cache=job/'work'
                if not keys:
                    import hashlib
                    config=slot/'toolchain.json'
                    identity=json.dumps([manifest,report['engine_head'],chip,version,report['toolchain'],config.read_text(encoding='utf-8') if config.exists() else ''],sort_keys=True)
                    identity += '|registered-v076|' + title
                    cache_identity=hashlib.sha256(identity.encode()).hexdigest()
                    cache=reliability.begin_cache(slot/'work-cache',cache_identity,emit);shared_cache=True
                cache.mkdir(parents=True,exist_ok=True)
                report['work_cache']=str(cache)
                emit('[Work] '+str(cache))
                checkpoint=''
                if source.suffix.lower()=='.nup':
                    checkpoint=checkpoint_path(slot if shared_cache else job,manifest,report['engine_head'])
                    emit('[Phase] Preparing verified NUP extraction')
                cmd=[python,'-u','-c',DRIVER,Path(__file__).with_name('nup_stream.py'),checkpoint,source,'--title-id',title,'--package',version,'--platform','ios','--keep-extracted','--progress','lines','--work-dir',cache,'--profile-out',cache/'profile','-o',ipa]
                if keys:cmd+=['-k',Path(keys).resolve()]
                stage('Running native Windows game builder')
                def redact(s):emit(s.replace(str(Path(keys).resolve()),'<local key file>') if keys else s)
                rc=run_stream(cmd,checkout/'frontend-qt',env,redact)
                report['exit_code']=rc;emit(f'Build exit code: {rc}')
                if rc & 0xffffffff in (0xc0000017,0xc000012d):
                    raise BuildError('Windows reported a memory allocation failure. Close unused apps, check free disk space for paging, then retry the same input.')
                if rc or not ipa.is_file():raise BuildError('Builder failed; no validated IPA. Keep the work cache for retry.')
                stage('Rechecking input integrity after build')
                if input_fingerprint(source,progress=hash_progress)!=manifest:raise BuildError('Game input changed during compilation.')
                stage('Checking executable identity and IPA structure')
                report['extracted_module_checks']=verify_built_modules(root,cache,title,version,p,experimental)
                result=validate_ipa(ipa)
                verify_bundle(result,title)
                if shared_cache:report['cache_manifest']=reliability.finish_cache(cache,cache_identity,emit)
                os.replace(ipa,final_ipa)
                report['ipa']=result;report['status']='ipa_structurally_valid'
                emit('[Output] '+str(final_ipa)+' — IPA structure verified; signing and gameplay untested.')
        except Exception as e:
            if shared_cache:
                try:(cache/reliability.MARKER).unlink(missing_ok=True)
                except OSError:emit('[Warning] Could not clear cache validation marker')
            report['status']='failed';report['error']=reliability.redact(e,keys);emit('[ERROR] '+report['error']);raise BuildError(f"{report['error']}. Report: {job}") from None
        finally:
            stop.set();thread.join()
            dump_json(job/'build-report.json',report)
    return job


def inventory(base,out,log=print):
    slot,_,_=locations(base)
    with lock(slot):
        _,_,_,root,_=prepare(base,log)
        entries=catalog(root);dest=Path(out).resolve();dest.mkdir(parents=True,exist_ok=True)
        dump_json(dest/f'{NAME}-profiles.json',{'engine':PIN,'profile_count':len(entries),'profiles':entries,'note':'Registered profiles only; no device gameplay verification.'})
        return dest/f'{NAME}-profiles.json',len(entries)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',default=str(Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'NXFusionVisualStudio'))
    sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('configure');c.add_argument('key',choices=['ios_sdk','metal_dir']);c.add_argument('path')
    c=sub.add_parser('catalog');c.add_argument('--out',required=True)
    c=sub.add_parser('build');c.add_argument('source');c.add_argument('--title',default='');c.add_argument('--version',default='auto');c.add_argument('--chip',choices=CHIPS,default='auto');c.add_argument('--out',required=True);c.add_argument('--keys')
    a=p.parse_args()
    try:
        if a.command=='configure':print(configure(a.base,a.key,a.path))
        elif a.command=='catalog':print(inventory(a.base,a.out))
        else:print(build(a.base,a.source,a.title,a.version,a.out,a.chip,keys=a.keys))
    except (BuildError,OSError,ValueError,RuntimeError) as e:p.exit(1,str(e)+'\n')
