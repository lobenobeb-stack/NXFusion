"""NXFusion's isolated Apple Silicon build backend; credited nxnative source, no game downloads."""
import argparse, contextlib, hashlib, json, os, platform, plistlib, re, shutil, struct, subprocess, sys, tempfile, time
from pathlib import Path
from .build import BuildError, dump_json, validate_ipa, sha
from .engine import git
from .auto_input import detect
from . import package_identity
from .release import NAME, VERSION
from .nup_stream import checkpoint_path
from .mac_programs079 import select_nup_version, program_args
from .game_compat import profile, audit
from .next_windows import (UPSTREAM, REPO as ADAPTER_REPO, PIN as WINDOWS_PIN, package_input,
                           select_profile, check_nup_modules, verify_built_modules, verify_bundle, catalog)
from .windows_build import input_fingerprint, run_stream, env_for, integrity_line
from . import mac_reliability as reliability
from . import p3r_mac079 as p3r
from . import production_graphics as production

PIN = 'e8d2567d3dd701c332b00a2ec93dfd542aecb2df'
REPO = 'https://github.com/seedds/nxnative.git'
XCODE_VERSION = '27.2'
PACKAGES = ['lz4','capstone>=5,<6','fonttools','nsz','zbic','backports.zstd','zstandard','Pillow']


def locations(base):
    slot=Path(base).resolve()/'upstream-runtimes'/('fusion077-mac-'+PIN[:12])
    return slot,slot/'engine',slot/'venv/bin/python'


def require_mac():
    if sys.platform!='darwin' or platform.machine().lower()!='arm64':
        raise BuildError('This backend requires Apple Silicon macOS. On Windows use the Windows build or private GitHub Actions.')


@contextlib.contextmanager
def lock(slot):
    import fcntl
    slot.mkdir(parents=True,exist_ok=True)
    with (slot/'build.lock').open('a+b') as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as e:raise BuildError('Another NXFusion Mac setup/build is running.') from e
        try:yield
        finally:fcntl.flock(f,fcntl.LOCK_UN)


def environment(python):
    env=env_for(max(1,min(2,os.cpu_count() or 1)))
    for k in list(env):
        if k.startswith(('NXW_','NSPB_','DMSH_')) or k in ('XLATE','XLATE_DIR','SPIRV_CROSS','MAC_SIGN','PREBAKE','GPU','MAC_GPU','MAC_GPU_FAMILY','MAC_APP','MACOSX_DEPLOYMENT_TARGET'):
            env.pop(k,None)
    env['PATH']=os.pathsep.join((str(python.parent),'/opt/homebrew/bin',env.get('PATH','')))
    env['DM_REWRITE_J']='1'
    # Select the engine's known Xcode without changing system xcode-select.
    if not env.get('DEVELOPER_DIR'):
        for app in ('Xcode-27.2.app','Xcode_27.2.app'):
            candidate=Path('/Applications')/app/'Contents/Developer'
            if (candidate/'usr/bin/xcodebuild').is_file():
                env['DEVELOPER_DIR']=str(candidate);break
    return env


def command(cmd,cwd,env,log):
    rc=run_stream(cmd,cwd,env,log)
    if rc:raise BuildError(f'{Path(str(cmd[0])).name} exited {rc}; inspect the log.')


def verify(root):
    if not (root/'scripts/build_ipa_from_nsp.py').is_file() or not (root/'LICENSE').is_file():raise BuildError('Mac engine source is incomplete.')
    if git(root,'rev-parse','HEAD')!=PIN or git(root,'status','--porcelain','--untracked-files=no'):
        raise BuildError('Mac engine revision or tracked source changed; no source overwritten.')
    return root


def fetch(base,log=print):
    slot,root,python=locations(base);slot.mkdir(parents=True,exist_ok=True)
    if not root.exists():
        tmp=Path(tempfile.mkdtemp(prefix='.engine-',dir=slot))
        try:
            git(tmp,'init',log=log);git(tmp,'config','core.autocrlf','false')
            git(tmp,'fetch','--depth=1','--no-tags',REPO,PIN,log=log)
            if git(tmp,'rev-parse','FETCH_HEAD')!=PIN:raise BuildError('Unexpected fetched source revision.')
            git(tmp,'checkout','--detach',PIN,log=log);verify(tmp);tmp.rename(root)
        finally:
            if tmp.exists():shutil.rmtree(tmp)
    return verify(root)


def prepare(base,log=print,*,install_brew=False):
    require_mac();slot,root,python=locations(base);root=fetch(base,log);env=environment(python)
    from .dependencies import ensure
    ensure(python, slot/'dependencies.json', {'pin': PIN, 'packages': PACKAGES}, env, command, log)
    if install_brew:
        brew=shutil.which('brew',path=env['PATH'])
        if not brew:raise BuildError('Install Homebrew from brew.sh and Xcode 27.2 from Apple before setup.')
        command([brew,'install','xcodegen','zstd','glslang'],slot,env,log)
    return root,python,env


def check_toolchain_versions(xcode,metal,lock_path,sdk):
    lines=xcode.splitlines()
    if not lines or lines[0].strip()!='Xcode '+XCODE_VERSION:
        raise BuildError('NXFusion requires Xcode '+XCODE_VERSION+' for this pinned engine. Select it using DEVELOPER_DIR; do not replace the shader lock.')
    records=dict(line.split('\t',1) for line in Path(lock_path).read_text(encoding='utf-8').splitlines() if '\t' in line and not line.startswith('#'))
    actual=metal.splitlines()[0].strip() if metal.splitlines() else ''
    if not actual or actual!=records.get('metal_'+sdk):
        raise BuildError('Metal compiler does not match this engine lock for '+sdk+'. Install Xcode '+XCODE_VERSION+' and its MetalToolchain component.')
    return actual


def preflight(slot,env,log=print,target='ios'):
    """Compile, link and compile Metal; never report missing SDKs as ready."""
    if target not in ('ios','mac-app'):raise BuildError('Unknown build target')
    dump_json(slot/('preflight-'+target+'.json'),{'engine_pin':PIN,'target':target,'compile_link_metal_passed':False,'gameplay_verified':False})
    sdk='iphoneos' if target=='ios' else 'macosx';triple='arm64-apple-ios26.0' if target=='ios' else 'arm64-apple-macos26.6'
    for tool in ('xcodegen','zstd','glslangValidator'):
        if not shutil.which(tool,path=env['PATH']):raise BuildError('Missing '+tool+'; run Setup Mac tools.')
    def capture(args):
        r=subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace',timeout=180)
        if r.stdout.strip():log(r.stdout.strip())
        if r.stderr.strip():log(r.stderr.strip())
        if r.returncode:raise BuildError('Apple toolchain failed: '+' '.join(args))
        return r.stdout.strip()
    xcode=capture(['xcodebuild','-version']); sdk_path=capture(['xcrun','--sdk',sdk,'--show-sdk-path'])
    metal=capture(['xcrun','--sdk',sdk,'metal','--version'])
    sdk_version=capture(['xcrun','--sdk',sdk,'--show-sdk-version'])
    lock_path=slot/'engine/dm/gfx/tools/dmsh_chain.lock'
    check_toolchain_versions(xcode,metal,lock_path,sdk)
    if target=='ios':
        # iOS pipeline also needs the Mac host/decoder and its shader tools.
        check_toolchain_versions(xcode,capture(['xcrun','--sdk','macosx','metal','--version']),lock_path,'macosx')
    with tempfile.TemporaryDirectory(prefix='probe-',dir=slot) as d:
        p=Path(d); (p/'test.c').write_text('int main(void) { return 0; }\n');(p/'test.metal').write_text('#include <metal_stdlib>\nusing namespace metal;\nkernel void probe(device uint *x [[buffer(0)]], uint i [[thread_position_in_grid]]) { x[i]=i; }\n')
        command(['xcrun','--sdk',sdk,'clang','-target',triple,'-isysroot',sdk_path,'-c',p/'test.c','-o',p/'test.o'],p,env,log)
        command(['xcrun','--sdk',sdk,'clang','-target',triple,'-isysroot',sdk_path,p/'test.o','-o',p/'test'],p,env,log)
        command(['xcrun','--sdk',sdk,'metal','-c',p/'test.metal','-o',p/'test.air'],p,env,log)
        command(['xcrun','--sdk',sdk,'metallib',p/'test.air','-o',p/'test.metallib'],p,env,log)
        if not all((p/n).is_file() and (p/n).stat().st_size>0 for n in ('test.o','test','test.air','test.metallib')):raise BuildError('Toolchain probe outputs missing.')
        from .iosbuild import verify_arm64_object
        verify_arm64_object(p/'test.o')
        inspect_macho(p/'test',2 if target=='ios' else 1)
        with (p/'test.metallib').open('rb') as m:
            if m.read(4)!=b'MTLB':raise BuildError('Expected a Metal library, not an empty or unrelated output.')
        if target=='mac-app':command([p/'test'],p,env,log)
    data={'engine_pin':PIN,'target':target,'xcode':xcode,'sdk':sdk_path,'sdk_version':sdk_version,'metal':metal,'metal_lock_matched':True,'compile_link_metal_passed':True,'gameplay_verified':False}
    dump_json(slot/('preflight-'+target+'.json'),data);log('[Ready] Compiler, linker and Metal passed; no gameplay tested.');return data


def setup(base,log=print,*,target=None):
    if target not in (None,'ios','mac-app'):raise BuildError('Unknown build target')
    require_mac();slot,_,_=locations(base)
    with lock(slot):
        root,python,env=prepare(base,log,install_brew=True)
        for requested in (('ios','mac-app') if target is None else (target,)):preflight(slot,env,log,requested)
    return slot


def select_input(root,source,title,version,keys=None,*,python=None,env=None,log=print):
    source=Path(source).resolve(strict=True)
    if package_input(source):
        if not keys or not Path(keys).is_file():raise BuildError('Choose your authorized local key file.')
        if python is None or env is None:raise BuildError('Prepare the pinned local engine before package identification.')
        d=package_identity.identify(root,python,env,source,keys,title,version,log=log)
    else:d=detect(source,title,version,allow_indexed_nup=True)
    p=profile(root,d['title']);version=select_profile(d,p)
    if d.get('kind')=='nup':version=select_nup_version(d['source'],d,p,version)
    if not p or version not in p['builds'] or 'main' not in p['builds'][version]['modules']:raise BuildError('Registered executable identity required.')
    if not package_input(source):
        result=audit(root,d['source'],d['title'],version)
        if result['blockers']:raise BuildError('; '.join(result['blockers']))
    return d['source'],d['title'],version,p


def inspect_macho(binary,expected_platform):
    binary=Path(binary)
    with binary.open('rb') as f:
        header=f.read(32)
        if len(header)!=32:raise BuildError('Short Mac executable.')
        magic,cpu,_,ft,ncmd,size,_,_=struct.unpack('<8I',header)
        if (magic,cpu,ft)!=(0xfeedfacf,0x100000c,2) or size>16*1024**2 or ncmd>size//8:raise BuildError('Expected thin ARM64 Apple executable.')
        commands=f.read(size)
        if len(commands)!=size:raise BuildError('Truncated Mach-O commands.')
    pos=0;platforms=[];entry=False
    for i in range(ncmd):
        if pos+8>len(commands):raise BuildError('Truncated Mach-O command.')
        kind,n=struct.unpack_from('<II',commands,pos)
        if n<8 or n%8 or pos+n>len(commands):raise BuildError('Invalid Mach-O command.')
        if kind==0x32:
            if n<24:raise BuildError('Invalid LC_BUILD_VERSION.')
            platforms.append(struct.unpack_from('<I',commands,pos+8)[0])
        elif kind in (0x24,0x25,0x2f,0x30):platforms.append({0x24:1,0x25:2}.get(kind,-1))
        if kind==0x80000028:
            if n<24:raise BuildError('Invalid LC_MAIN.')
            entry=True
        pos+=n
    if pos!=size or not platforms or any(x!=expected_platform for x in platforms) or not entry:raise BuildError('Expected '+('macOS' if expected_platform==1 else 'iOS device')+' ARM64 executable with entry point.')
    return True


def validate_app(path,title):
    path=Path(path).resolve();plist=path/'Contents/Info.plist'
    if not plist.is_file() or plist.stat().st_size>1024*1024:raise BuildError('Mac app Info.plist missing or oversized.')
    info=plistlib.loads(plist.read_bytes());exe=info.get('CFBundleExecutable')
    if not isinstance(exe,str) or not re.fullmatch(r'[^/\\:]+',exe) or exe in ('.','..'):raise BuildError('Invalid Mac executable name.')
    binary=path/'Contents/MacOS'/exe
    if binary.is_symlink() or not binary.is_file() or not binary.resolve().is_relative_to(path):raise BuildError('Mac app executable missing.')
    inspect_macho(binary,1)
    record={'bundle_id':info.get('CFBundleIdentifier'),'executable_sha256':sha(binary),'validated':'macOS app metadata and executable only'}
    verify_bundle(record,title);return record


def build(base,source,title,version,out,target='ios',keys=None,log=print):
    require_mac()
    if target not in ('ios','mac-app'):raise BuildError('Unknown target.')
    source=Path(source).resolve(strict=True);out=Path(out).resolve()
    if package_input(source):source=package_identity.package_folder(source)
    if source.is_dir() and out.is_relative_to(source):raise BuildError('Choose output outside game input.')
    out.mkdir(parents=True,exist_ok=True);job=Path(tempfile.mkdtemp(prefix=NAME+'-Mac-',dir=out));slot,_,_=locations(base)
    pending=job/('game.pending.ipa' if target=='ios' else 'game.pending.app');final=job/('game.ipa' if target=='ios' else 'game.app')
    started=time.monotonic();stage='setup';cache=None;shared_cache=False
    report={'schema':1,'status':'started','engine_pin':PIN,'target':target,'playable_verified':False,'builder_version':VERSION}
    with (job/'build.log').open('w',encoding='utf-8',buffering=1) as f:
        def emit(line):
            line=reliability.redact(line,keys)
            f.write(line+'\n');log(line)
        def progress(n,count,seconds):emit(integrity_line(input_size,n,count,seconds))
        try:
            with lock(slot):
                root,python,env=prepare(base,emit)
                stage='input'
                source,title,version,p=select_input(root,source,title,version,keys,python=python,env=env,log=emit)
                report.update(title_id=title,version=version)
                p3r_active=p3r.selected(target,title,version,p,PIN)
                emit(f'[Profile] {p["name"]} {version} · registered, not device-verified')
                stage='toolchain'
                tool=preflight(slot,env,emit,target);report['toolchain']=tool
                stage='input'
                input_size=source.stat().st_size if source.is_file() else None
                emit('[Phase] Hashing game input');manifest=input_fingerprint(source,progress=progress);report['input_manifest']=manifest
                # Do not share keyed inputs; cache otherwise scoped to source bytes, engine, target and tools.
                production_variant=production.variant()
                report['production_graphics']=dict(production_variant,gameplay_verified=False)
                identity=hashlib.sha256(json.dumps([PIN,title,version,target,manifest,tool,production_variant],sort_keys=True).encode()).hexdigest()
                stage='storage'
                report['storage']={'output':reliability.storage_check(job,manifest['bytes'],emit),'work':reliability.storage_check(slot,manifest['bytes'],emit)}
                stage='cache'
                if keys or p3r_active:
                    cache=job/'work';cache.mkdir(parents=True,exist_ok=True)
                else:
                    cache=reliability.begin_cache(slot/'work-cache',identity,emit);shared_cache=True
                report['work_cache']=str(cache);emit('[Work] '+str(cache))
                cmd=[python,'-u',root/'scripts/build_ipa_from_nsp.py',source,'--title-id',title,'--package',version,'--platform',target,'--keep-extracted','--progress','lines','--work-dir',cache,'--profile-out',cache/'profile','--bundle-id','org.nxnative.'+title.lower(),'-o',pending]
                if source.is_file():cmd+=program_args(source,title)
                if keys:cmd+=['-k',Path(keys).resolve()]
                stage='compile'
                emit('[Phase] Running native Apple Silicon game compiler')
                with p3r.engine(root,job,p3r_active,report,emit) as prepared_root:
                    with production.engine(prepared_root,job,production_variant,report,emit) as compile_root:
                        cmd[2]=compile_root/'scripts/build_ipa_from_nsp.py'
                        cmd,build_env=p3r.configure(cmd,env,p3r_active)
                        if source.suffix.lower()=='.nup':
                            checkpoint=checkpoint_path(slot if shared_cache else job,manifest,PIN)
                            cmd[2:2]=[Path(__file__).with_name('nup_stream.py'),checkpoint]
                        command(cmd,compile_root,build_env,emit)
                emit('[Phase] Rechecking input integrity after build')
                stage='validation'
                if input_fingerprint(source,progress=progress)!=manifest:raise BuildError('Input changed during compilation.')
                report['extracted_module_checks']=verify_built_modules(root,cache,title,version,p,False)
                if p3r_active:p3r.verify_rewrite(cache,report)
                if target=='ios':
                    result=validate_ipa(pending);verify_bundle(result,title);report['ipa']=result;status='ipa_structurally_valid'
                else:report['app']=validate_app(pending,title);status='app_structurally_valid'
                stage='publish'
                if shared_cache:report['cache_manifest']=reliability.finish_cache(cache,identity,emit)
                os.replace(pending,final);report['status']=status;report['elapsed_seconds']=round(time.monotonic()-started,2);emit('[Output] '+str(final)+' — structure verified, gameplay untested.')
        except Exception as e:
            if shared_cache:
                try:(cache/reliability.MARKER).unlink(missing_ok=True)
                except OSError as cleanup_error:emit('[Warning] Could not invalidate work cache marker: '+str(cleanup_error))
            reliability.failure_report(report,e,stage,started,keys);emit('[ERROR] '+report['failure_kind']+' / '+stage+': '+report['error']);raise BuildError(f"{report['error']}. Report: {job}") from None
        finally:dump_json(job/'build-report.json',report)
    return job


def inventory(base,out,log=print):
    require_mac();slot,_,_=locations(base)
    with lock(slot):root=fetch(base,log);entries=catalog(root)
    dest=Path(out).resolve();dest.mkdir(parents=True,exist_ok=True);p=dest/f'{NAME}-mac-profiles.json'
    dump_json(p,{'engine':PIN,'profile_count':len(entries),'profiles':entries,'gameplay_verified':False});return p,len(entries)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',default=str(Path.home()/'.local/share/NXFusionVisualStudio'))
    s=p.add_subparsers(dest='command',required=True);setup_parser=s.add_parser('setup');setup_parser.add_argument('--target',choices=('ios','mac-app'));c=s.add_parser('catalog');c.add_argument('--out',required=True)
    b=s.add_parser('build');b.add_argument('source');b.add_argument('--title',default='');b.add_argument('--version',default='auto');b.add_argument('--out',required=True);b.add_argument('--target',choices=('ios','mac-app'),default='ios');b.add_argument('--keys')
    a=p.parse_args()
    try:
        if a.command=='setup':print(setup(a.base,target=a.target))
        elif a.command=='catalog':print(inventory(a.base,a.out))
        else:print(build(a.base,a.source,a.title,a.version,a.out,a.target,a.keys))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:p.exit(1,str(e)+'\n')

if __name__=='__main__':main()
