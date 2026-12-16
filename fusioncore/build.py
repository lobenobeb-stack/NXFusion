"""Independent verified module preparation; optional explicit source-fork iOS build.
No NX2Apple or nspb_qt calls. Full game compilation still needs a maintained runtime.
"""
import hashlib, json, mmap, os, platform, plistlib, re, stat, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from .__main__ import survey

MAX_IMAGE = 512 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024

class BuildError(RuntimeError): pass

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def dump_json(path, data):
    path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')

def load_module(path, output, log=print):
    """Verify and unpack NSO segments. No executable code is rewritten or executed."""
    path=Path(path);output=Path(output)
    meta=survey(path)
    if meta['file_bytes']>MAX_IMAGE:raise BuildError('NSO exceeds the current 512 MiB per-module input budget')
    with path.open('rb') as src:
        h=src.read(256);flags=struct.unpack_from('<I',h,12)[0]
        if flags & 0x80:raise BuildError('ZBIC-compressed NSO is not implemented; no LZ4 fallback attempted')
        end=max(s['virtual_offset']+s['size'] for s in meta['segments'])
        if end+meta['bss_bytes']>MAX_IMAGE:raise BuildError('Module virtual image exceeds the current 512 MiB safety budget')
        output.mkdir(parents=True,exist_ok=False)
        records=[]
        image=output/'image.bin'
        with image.open('xb') as dst:
            dst.truncate(end) # logical zero fill for inter-segment gaps; BSS is recorded separately
            for i,s in enumerate(meta['segments']):
                off=struct.unpack_from('<I',h,16+i*16)[0];size=s['size'];stored=s['stored_size']
                src.seek(off);raw=src.read(stored)
                if len(raw)!=stored:raise BuildError('Truncated segment')
                if s['compressed'] and size:
                    if size>255*stored:raise BuildError('Implausible LZ4 expansion')
                    try:
                        import lz4.block
                    except ImportError:raise BuildError('Install LZ4: py -3.12 -m pip install --only-binary=:all: lz4') from None
                    try:raw=lz4.block.decompress(raw,uncompressed_size=size)
                    except Exception as exc:raise BuildError(f"{s['name']}: LZ4 decompression failed: {exc}") from exc
                if len(raw)!=size:raise BuildError('Decoded segment length mismatch')
                digest=hashlib.sha256(raw).hexdigest()
                checked=bool(flags & (1<<(i+3)))
                if checked and bytes.fromhex(digest)!=h[0xa0+i*32:0xc0+i*32]:raise BuildError(f"{s['name']}: NSO segment SHA-256 mismatch")
                dst.seek(s['virtual_offset']);dst.write(raw)
                records.append({**s,'sha256':digest,'header_hash_checked':checked})
                log(f"[Module] {path.name} / {s['name']}: {stored:,} → {size:,} bytes; {'hash verified' if checked else 'no header hash flag'}")
        if sha(path)!=meta['sha256']:raise BuildError('Source module changed during preparation')
    meta.update(status='image_prepared',segments=records,image_bytes=end,image_sha256=sha(image),note='Unmodified decoded memory image; BSS excluded; no relocation, native translation, or gameplay validation')
    with image.open('rb') as f:
        f.seek(4);b=f.read(4);off=struct.unpack('<I',b)[0] if len(b)==4 else -1
        if 0<=off<=end-8:
            f.seek(off);mod=f.read(8)
            if mod[:4]==b'MOD0':meta['mod0_offset']=off;meta['dynamic_offset']=off+struct.unpack_from('<i',mod,4)[0]
        ro=records[1];f.seek(ro['virtual_offset']);remaining=ro['size'];tail=b'';found=False;needle=b'SwitchVirtualAddressSpaceSize'
        while remaining:
            chunk=f.read(min(remaining,1024*1024));remaining-=len(chunk)
            if not chunk:break
            if needle in tail+chunk:found=True;break
            tail=chunk[-len(needle):]
        meta['ue_address_option_present']=found
    from .reloc import inventory, RelocError
    try:
        if end:
            with image.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mapped:
                meta['relocation_inventory']=inventory(mapped,records,meta['bss_bytes'])
        else:meta['relocation_inventory']={'status':'no_mod0'}
    except RelocError as exc:
        meta['relocation_inventory']={'status':'unsupported_or_invalid','reason':str(exc)}
    inv=meta['relocation_inventory'];log(f"[Link analysis] {path.name}: {inv['status']}; {inv.get('slots',0):,} known relocation slots, {inv.get('import_count',0):,} imported names")
    dump_json(output/'module.json',meta)
    return meta

def prepare(source,title,version,out,log=print):
    """Create an isolated private job with real extracted-module preparation and status."""
    if not re.fullmatch(r'[0-9a-fA-F]{16}',title) or not re.fullmatch(r'v\d+',version):raise BuildError('Provide a 16-digit title ID and v<number> update')
    source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix=title.upper()+'-'+version+'-',dir=out))
    report={'schema':1,'title_id':title.upper(),'version':version,'identity_note':'Title/version supplied by user; module build IDs are read from files.','status':'started','modules':{},'native_ipa':False,'playable_verified':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s):f.write(s+'\n');f.flush();log(s)
        try:
            if source.is_dir():
                root=source/'ExeFS' if (source/'ExeFS').is_dir() else source
                candidates=[root/'main'] if (root/'main').is_file() else [root/'main.nso']
                candidates += sorted(p for p in root.iterdir() if p.is_file() and re.fullmatch(r'(?:rtld|sdk|subsdk\d+)(?:\.nso)?',p.name))
            elif source.is_file() and source.name in ('main','main.nso'):
                root=source.parent;candidates=[source]+sorted(p for p in root.iterdir() if p.is_file() and re.fullmatch(r'(?:rtld|sdk|subsdk\d+)(?:\.nso)?',p.name))
            else:raise BuildError('Independent preparation requires extracted ExeFS/main or the ExeFS folder; container extraction is not implemented')
            if not candidates[0].is_file():raise BuildError('No main executable in selected directory')
            names=[p.name.removesuffix('.nso') for p in candidates]
            if len(set(names))!=len(names):raise BuildError('Duplicate module names')
            # Budget the whole job before allocating module images.
            total=0
            for p in candidates:
                m=survey(p);total+=max(s['virtual_offset']+s['size'] for s in m['segments'])+m['bss_bytes']
            if total>MAX_TOTAL:raise BuildError('Combined modules exceed current 1 GiB preparation budget')
            emit('[1/3] Input discovery: '+', '.join(names))
            emit('[2/3] Decode NSO sections and verify declared hashes')
            for p,n in zip(candidates,names):
                report['modules'][n]=load_module(p,job/n,emit)
            emit('[3/3] Record build IDs and memory layout')
            if not report['modules']['main']['ue_address_option_present']:emit('[Discovery] No Unreal virtual-address option string in main rodata; generic string matcher may not apply.')
            report['status']='prepared_only';emit('[STOP] Translation, graphics runtime and game IPA compilation are not implemented in independent Core.')
        except Exception as exc:
            report['status']='failed';report['error']=str(exc);emit('[ERROR] '+str(exc));dump_json(job/'build-report.json',report);raise BuildError(f'{exc}. Report: {job}') from exc
        dump_json(job/'build-report.json',report)
    return job

def inspect_ios_binary(stream, framework=False):
    h=stream.read(32)
    if len(h)!=32:raise BuildError('Short Mach-O header')
    magic,cpu,sub,ft,ncmd,sz,_,_=struct.unpack('<8I',h)
    if (magic,cpu,ft)!=(0xfeedfacf,0x100000c,6 if framework else 2) or sz>16*1024*1024 or ncmd>sz//8:raise BuildError('Expected arm64 Mach-O executable with bounded commands')
    cmds=stream.read(sz)
    if len(cmds)!=sz:raise BuildError('Truncated Mach-O commands')
    p=0;platforms=[];entry=False
    for i in range(ncmd):
        if p+8>sz:raise BuildError('Malformed load command')
        kind,size=struct.unpack_from('<II',cmds,p)
        if size<8 or size%8 or p+size>sz:raise BuildError('Malformed load command size')
        if kind==0x32:
            if size<24 or struct.unpack_from("<I",cmds,p+20)[0] > (size-24)//8:raise BuildError("Invalid build-version command")
            platforms.append(struct.unpack_from('<I',cmds,p+8)[0])
        elif kind==0x25:
            if size<16:raise BuildError('Invalid version command')
            platforms.append(2)
        elif kind in (0x24,0x2f,0x30):platforms.append(-1)
        if kind==0x80000028:
            if size<24 or entry:raise BuildError('Malformed LC_MAIN')
            entry=True
        p+=size
    if p != sz or platforms != [2] or entry == framework:
        raise BuildError("Expected an iOS device framework without LC_MAIN" if framework
                         else "Expected an iOS device executable with LC_MAIN")


def validate_probe(metadata, binary):
    try:
        info = plistlib.loads(metadata)
    except (ValueError, plistlib.InvalidFileException) as error:
        raise BuildError("Unreadable DmGameProbe metadata") from error
    if (not isinstance(info, dict) or info.get("CFBundleExecutable") != "DmGameProbe"
            or info.get("CFBundlePackageType") != "FMWK" or not info.get("CFBundleIdentifier")):
        raise BuildError("Invalid DmGameProbe framework metadata")
    inspect_ios_binary(binary, framework=True)


def validate_ipa(path):
    """Validate ZIP paths, game framework and main arm64 iOS Mach-O header/load commands (not signature or gameplay)."""
    path=Path(path)
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(set(names))!=len(names) or any(n.startswith(('/', '\\')) or '\\' in n or ':' in n or '..' in n.split('/') for n in names):raise BuildError('Unsafe or duplicate IPA archive paths')
        if any(stat.S_ISLNK(i.external_attr >> 16) or i.flag_bits & 1 for i in z.infolist()):raise BuildError('IPA contains symbolic links or encrypted ZIP members')
        plists=[n for n in names if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',n)]
        if len(plists)!=1:raise BuildError('Expected one primary iOS app')
        if z.getinfo(plists[0]).file_size>1024*1024:raise BuildError('Oversized Info.plist')
        info=plistlib.loads(z.read(plists[0]))
        if not isinstance(info,dict):raise BuildError('Invalid app Info.plist')
        exe=info.get('CFBundleExecutable','')
        if not isinstance(exe,str) or not re.fullmatch(r'[^/\\:]+',exe) or exe in ('.','..'):raise BuildError('Invalid app executable name')
        name=plists[0].rsplit('/',1)[0]+'/'+exe
        if name not in names:raise BuildError('App executable missing from IPA')
        with z.open(name) as stream:
            inspect_ios_binary(stream)
        root = name.rsplit("/", 1)[0] + "/"
        probe = root + "Frameworks/DmGameProbe.framework/"
        members = [n for n in names if "dmgameprobe.framework" in n.casefold().split("/")]
        if members or root + "ExportedGame/manifest.tsv" in names:
            meta = probe + "Info.plist"
            binary = probe + "DmGameProbe"
            if (any(not n.startswith(probe) for n in members) or meta not in names
                    or binary not in names or z.getinfo(meta).file_size > 1024*1024):
                raise BuildError("Missing or misplaced DmGameProbe framework")
            with z.open(binary) as stream:
                validate_probe(z.read(meta), stream)
    return {'bundle_id':info.get('CFBundleIdentifier'),'sha256':sha(path),'bytes':path.stat().st_size,'validated':'archive_and_arm64_ios_structure_only'}

def verify_build_artifact(path, report_path):
    """Check a completed report against the exact IPA and stream every ZIP member.
    Does not sign, install, execute, or establish gameplay.
    """
    path=Path(path);report_path=Path(report_path)
    if report_path.stat().st_size>16*1024*1024:raise BuildError('Oversized build report')
    report=json.loads(report_path.read_text(encoding='utf-8'))
    if not isinstance(report,dict) or report.get('status')!='ipa_structurally_valid':raise BuildError('A completed build report is required')
    record=report.get('ipa')
    if not isinstance(record,dict):raise BuildError('Build report has no IPA fingerprint')
    actual=validate_ipa(path)
    if record.get('sha256')!=actual['sha256'] or record.get('bytes')!=actual['bytes']:raise BuildError('IPA does not match its build report')
    members=0;expanded=0
    try:
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                if member.is_dir():continue
                # Bound each read; CRC is checked by ZipExtFile at EOF.
                count=0
                with z.open(member) as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''):count+=len(chunk)
                if count!=member.file_size:raise BuildError('IPA member size mismatch: '+member.filename)
                expanded+=count;members+=1
    except (zipfile.BadZipFile,RuntimeError,OSError) as e:raise BuildError('IPA payload verification failed: '+str(e)) from e
    if sha(path)!=actual['sha256']:raise BuildError('IPA changed during verification')
    return {'schema':1,'title_id':report.get('title_id'),'version':report.get('version'),'ipa':actual,'zip_members_verified':members,'expanded_bytes':expanded,'archive_integrity_verified':True,'signature_verified':False,'playable_verified':False,'note':'Exact unsigned artifact and ZIP payload verified; no device execution or signature verification.'}


def fork_build(engine,source,title,version,out,keys=None,log=print):
    """Explicit Apple Silicon local checkout build, not an independent compiler."""
    if sys.platform!='darwin' or platform.machine()!='arm64':raise BuildError('Full source-fork game compilation requires Apple Silicon macOS; Windows independent compiler is not implemented.')
    if not re.fullmatch(r'[0-9a-fA-F]{16}',title) or not re.fullmatch(r'v\d+',version):raise BuildError('Provide title ID and version')
    engine=Path(engine).resolve();source=Path(source).resolve();out=Path(out).resolve()
    script=engine/'scripts/build_ipa_from_nsp.py'
    if not script.is_file() or not (engine/'dm/host').is_dir():raise BuildError('Select the local, trusted NXNative-derived engine source checkout, not NX2Apple.')
    if not (source.is_dir() or source.is_file() and source.suffix.lower()=='.nup'):raise BuildError('Source-fork input must be a supported dump/package directory, existing work folder or NUP file; not a raw main.')
    if keys and not Path(keys).is_file():raise BuildError('Selected key file does not exist')
    out.mkdir(parents=True,exist_ok=True);job=Path(tempfile.mkdtemp(prefix='fork-'+title.upper()+'-',dir=out));ipa=job/'game.ipa'
    cmd=[sys.executable,'-u',str(script),str(source),'--title-id',title.upper(),'--package',version,'--platform','ios','--progress','lines','-o',str(ipa)]
    if not (source/'extract').is_dir():cmd+=['--work-dir',str(job/'work')]
    if keys:cmd+=['-k',str(Path(keys).resolve())]
    report={'schema':1,'backend':'local_nxnative_derived_source_fork','title_id':title.upper(),'version':version,'playable_verified':False,'status':'started'}
    try:report['engine_commit']=subprocess.check_output(['git','-C',str(engine),'rev-parse','HEAD'],text=True).strip();report['engine_dirty']=bool(subprocess.check_output(['git','-C',str(engine),'status','--porcelain'],text=True).strip())
    except (OSError,subprocess.CalledProcessError):report['engine_commit']=None;report['engine_dirty']=None
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(line):f.write(line+'\n');f.flush();log(line)
        try:
            emit('[Backend] Local NXNative-derived source fork (not NX2Apple; not independent runtime)')
            for check in (['xcodebuild','-version'],['xcrun','--sdk','iphoneos','--show-sdk-path'],['xcrun','--sdk','iphoneos','metal','--version']):
                r=subprocess.run(check,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,check=False);emit(r.stdout.strip())
                if r.returncode:raise BuildError('Apple toolchain check failed: '+check[0])
            # No shell, no untested-compiler, shader-regression or heap-check bypass flags.
            env={k:v for k,v in os.environ.items() if not k.startswith('DM_') and k not in ('ALLOW_DAMAGED','ALLOW_SHADER_REGRESSIONS','ALLOW_OTHER_METAL','NO_HEAP_CHECK','PROVISIONAL','SURVEY_ONLY')};env['PYTHONUNBUFFERED']='1'
            with subprocess.Popen(cmd,cwd=engine,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace') as proc:
                for line in proc.stdout:emit(line.rstrip())
                code=proc.wait()
            if code or not ipa.is_file():raise BuildError(f'Compiler returned {code}; no verified IPA produced')
            report['ipa']=validate_ipa(ipa);report['status']='ipa_structurally_valid'
            from .artwork import export_build_icon
            report['library_icon']=export_build_icon(job,source if (source/'extract').is_dir() else job/'work',version)
            emit('[Output] IPA structure passed. Signing and device testing still required.')
        except Exception as exc:
            report['status']='failed';report['error']=str(exc);emit('[ERROR] '+str(exc));dump_json(job/'build-report.json',report);raise BuildError(f'{exc}. Report: {job}') from exc
        dump_json(job/'build-report.json',report)
    return job
