"""Compile an original iPhone Metal test app on a configured local toolchain."""
import hashlib, plistlib, tempfile, uuid, zipfile
from pathlib import Path
from .iosbuild import tool_path, run_cmd, verify_arm64_object
from .build import BuildError, validate_ipa, dump_json


def build_gpu_probe(clang, linker, sdk, out, log=print):
    clang, linker = map(tool_path, (clang, linker))
    sdk, out = Path(sdk).resolve(), Path(out).resolve()
    if not clang.is_file() or not linker.is_file():
        raise BuildError('Select trusted Clang and ld64.lld executables')
    if not all((sdk/'System/Library/Frameworks'/f'{x}.framework').is_dir() for x in ('UIKit','Foundation','Metal')) or not (sdk/'usr/lib').is_dir():
        raise BuildError('An authorized iPhoneOS SDK with UIKit, Foundation and Metal is required')
    native = Path(__file__).resolve().parent.parent/'native'
    source, shader = native/'ios_gpu_probe.m', native/'astc_fast.metal'
    if not source.is_file() or not shader.is_file():
        raise BuildError('Original diagnostic sources missing')
    out.mkdir(parents=True, exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='gpu-probe-',dir=out));app=job/'Payload'/'FusionGPUProbe.app';app.mkdir(parents=True)
    identity={'probe_id':uuid.uuid4().hex,'shader_sha256':hashlib.sha256(shader.read_bytes()).hexdigest()}
    report={'schema':2,**identity,'status':'started','commercial_game':False,'gpu_verified':False,'gameplay_verified':False,'signed_for_install':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s): f.write(s+'\n');f.flush();log(s)
        try:
            obj=job/'probe.o';exe=app/'FusionGPUProbe'
            emit('[1/3] Compile original Objective-C device test app')
            run_cmd([clang,'-target','arm64-apple-ios26.0','-isysroot',sdk,'-O2','-fobjc-arc','-fblocks','-c',source,'-o',obj],emit);verify_arm64_object(obj)
            emit('[2/3] Link iOS device executable')
            run_cmd([linker,'-arch','arm64','-platform_version','ios','26.0','26.0','-syslibroot',sdk,'-o',exe,obj,'-lSystem','-lobjc','-framework','Foundation','-framework','UIKit','-framework','Metal'],emit)
            (app/'astc_fast.metal').write_bytes(shader.read_bytes())
            (app/'probe-manifest.plist').write_bytes(plistlib.dumps(identity))
            info={'CFBundleExecutable':'FusionGPUProbe','CFBundleIdentifier':'org.nxfusion.gpuprobe','CFBundleName':'FusionGPUProbe','CFBundleDisplayName':'NXFusion GPU Test','CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'0.57','CFBundleSupportedPlatforms':['iPhoneOS'],'MinimumOSVersion':'26.0','UIDeviceFamily':[1,2],'UILaunchScreen':{},'LSRequiresIPhoneOS':True,'UIFileSharingEnabled':True,'LSSupportsOpeningDocumentsInPlace':True}
            (app/'Info.plist').write_bytes(plistlib.dumps(info));ipa=job/'FusionGPUProbe.ipa'
            emit('[3/3] Package and validate original diagnostic IPA')
            with zipfile.ZipFile(ipa,'x',compression=zipfile.ZIP_DEFLATED) as z:
                for p in sorted(app.iterdir()):
                    zi=zipfile.ZipInfo(p.relative_to(job).as_posix());zi.create_system=3;zi.external_attr=(0o100755 if p==exe else 0o100644)<<16;zi.compress_type=zipfile.ZIP_DEFLATED;z.writestr(zi,p.read_bytes())
            report['ipa']=validate_ipa(ipa);report['status']='probe_ipa_structurally_valid'
            emit('[Output] Unsigned original diagnostics only. Run on iPhone for GPU results.')
        except Exception as exc:
            report['status']='failed';report['error']=str(exc);emit('[ERROR] '+str(exc));raise BuildError(f'{exc}. Report: {job}') from exc
        finally: dump_json(job/'build-report.json',report)
    return job


def import_device_report(build_report, device_report, ipa):
    """Check a copied device report against the original diagnostic package.

    This is provenance matching, not a cryptographic attestation by Apple.
    Never converts a synthetic pass into game or runtime compatibility.
    """
    import json, re
    def load(path):
        path=Path(path)
        if path.stat().st_size>1024*1024:raise BuildError('Diagnostic report is oversized')
        def unique(pairs):
            out={}
            for k,v in pairs:
                if k in out:raise BuildError('Duplicate report field: '+k)
                out[k]=v
            return out
        try:obj=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique)
        except (ValueError,UnicodeError) as e:raise BuildError('Invalid diagnostic JSON') from e
        if not isinstance(obj,dict):raise BuildError('Expected a JSON object')
        return obj
    b,d=load(build_report),load(device_report)
    if b.get('schema')!=2 or b.get('status')!='probe_ipa_structurally_valid' or d.get('schema')!=2:
        raise BuildError('A matching v0.57 diagnostic build and device report are required')
    for key,n in [('probe_id',32),('shader_sha256',64)]:
        val=b.get(key)
        if not isinstance(val,str) or not re.fullmatch('[0-9a-f]{'+str(n)+'}',val) or d.get(key)!=val:
            raise BuildError('Diagnostic identity mismatch: '+key)
    actual=validate_ipa(ipa);record=b.get('ipa')
    if not isinstance(record,dict) or any(record.get(k)!=actual[k] for k in ('sha256','bytes')):
        raise BuildError('Original IPA does not match build report')
    try:
        with zipfile.ZipFile(ipa) as z:
            base='Payload/FusionGPUProbe.app/'
            manifest_path=base+'probe-manifest.plist';shader_path=base+'astc_fast.metal'
            if z.getinfo(manifest_path).file_size>65536 or z.getinfo(shader_path).file_size>1024*1024:raise BuildError('Oversized IPA diagnostic metadata')
            manifest=plistlib.loads(z.read(manifest_path))
            shader=z.read(shader_path)
            if manifest!={k:b[k] for k in ('probe_id','shader_sha256')} or hashlib.sha256(shader).hexdigest()!=b['shader_sha256']:
                raise BuildError('Original IPA diagnostic manifest or shader mismatch')
    except (KeyError,zipfile.BadZipFile,plistlib.InvalidFileException) as e:raise BuildError('Missing or invalid IPA diagnostic metadata') from e
    if type(d.get('passed')) is not bool or d.get('gameplay_verified') is not False:
        raise BuildError('Invalid diagnostic result flags')
    tests=d.get('tests',[]);expected={(f,g) for f in (1,2,3) for g in ('endpoints','gradient')};seen=set();good=True
    if not isinstance(tests,list) or len(tests)>6:raise BuildError('Invalid diagnostic fixture list')
    for row in tests:
        if not isinstance(row,dict) or type(row.get('format')) is not int or not isinstance(row.get('fixture'),str):raise BuildError('Invalid fixture record')
        key=(row['format'],row['fixture'])
        if key not in expected or key in seen:raise BuildError('Unknown or duplicate diagnostic fixture')
        seen.add(key)
        if type(row.get('passed')) is not bool:raise BuildError('Invalid fixture pass flag')
        if row['passed']:
            if any(type(row.get(k)) is not int or not 0<=row[k]<=2 for k in ('estimated_error','sample_max_error')):
                raise BuildError('Passing fixture has invalid channel errors')
        else:good=False
    passed=good and seen==expected and not d.get('error')
    if d['passed']!=passed:raise BuildError('Overall status conflicts with fixture evidence')
    if passed and (not isinstance(d.get('gpu'),str) or not d['gpu'].strip() or not isinstance(d.get('os'),str) or not d['os'].strip() or type(d.get('native_bc')) is not bool):
        raise BuildError('Missing device capability information')
    return {'schema':1,'probe_id':b['probe_id'],'shader_sha256':b['shader_sha256'],'reported_gpu':d.get('gpu'),'reported_os':d.get('os'),'reported_native_bc':d.get('native_bc'),'fixture_count':len(seen),'status':'reported_synthetic_pass' if passed else 'reported_failed_or_incomplete','original_package_matched':True,'hardware_attestation_verified':False,'gameplay_verified':False,'note':'User-supplied device report matched the original diagnostic artifact; not signed hardware attestation or a game test.'}
