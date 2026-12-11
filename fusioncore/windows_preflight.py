"""Probe the local source fork's selected Windows compiler, SDK, linker, Metal tools."""
import json, re, subprocess, sys, tempfile
from pathlib import Path
from .build import BuildError,dump_json
from .iosbuild import verify_arm64_object
from .toolprobe import verify_executable

DISCOVER='''import json,sys
sys.path.insert(0,sys.argv[1])
import toolchain as t
p=lambda x: str(x) if x else None
s=t.ios_sdk()
v=t.sdk_settings(s)[0] if s else None
print(json.dumps(dict(clang=p(t.llvm_tool('clang')),linker=p(t.llvm_tool('ld64.lld')),metal=p(t.metal_tool('iphoneos','metal')),metallib=p(t.metal_tool('iphoneos','metallib')),sdk=p(s),sdk_version=v,deployment=str(t.setting('ios_deployment','26.0')),metal_target=str(t.setting('metal_ios_target','18.0')))))'''

def command(args,root,env,log,timeout=120):
    args=[str(a) for a in args]
    try:r=subprocess.run(args,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace',timeout=timeout)
    except subprocess.TimeoutExpired:raise BuildError(f'{Path(args[0]).name} timed out') from None
    for line in r.stdout.splitlines():log(line)
    if r.returncode:raise BuildError(f'{Path(args[0]).name} failed ({r.returncode}): '+r.stdout[-1200:])
    return r.stdout

def discover(root,env,log):
    raw=command([sys.executable,'-I','-c',DISCOVER,root/'win'],root,env,log)
    try:data=json.loads(raw.splitlines()[-1])
    except (ValueError,IndexError):raise BuildError('Cannot read selected runtime tools') from None
    for key in ('clang','linker','metal','metallib','sdk'):
        p=data.get(key)
        if not isinstance(p,str) or not (Path(p).is_dir() if key=='sdk' else Path(p).is_file()):raise BuildError('Missing configured '+key)
    for key in ('sdk_version','deployment','metal_target'):
        if not isinstance(data.get(key),str) or not re.fullmatch(r'\d+\.\d+(?:\.\d+)?',data[key]):raise BuildError('Invalid '+key+' version')
    return data

def preflight(root,out,log=print,workers=1):
    from .windows_build import status,env_for
    root=Path(root).resolve();status(root)
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    job=Path(tempfile.mkdtemp(prefix='windows-preflight-',dir=out));env=env_for(workers)
    report={'schema':1,'status':'failed','stages':{},'device_verified':False,'gameplay_verified':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s):f.write(s+'\n');f.flush();log(s)
        stage='discover'
        try:
            t=discover(root,env,emit);report['tools']=t;report['stages'][stage]='passed'
            sdk=Path(t['sdk']);dep=t['deployment'];target='arm64-apple-ios'+dep
            stage='compile_sdk'
            source=job/'probe.m';source.write_text('#import <Foundation/Foundation.h>\n#import <Metal/Metal.h>\nint main(void) { @autoreleasepool { return MTLCreateSystemDefaultDevice() ? 0 : 1; } }\n',encoding='utf-8')
            obj=job/'probe.o';exe=job/'probe'
            command([t['clang'],'-target',target,'-isysroot',sdk,'-fobjc-arc','-c',source,'-o',obj],root,env,emit);verify_arm64_object(obj);report['stages'][stage]='passed'
            stage='link_ios'
            command([t['linker'],'-arch','arm64','-platform_version','ios',dep,t['sdk_version'],'-syslibroot',sdk,'-o',exe,obj,'-lSystem','-lobjc','-framework','Foundation','-framework','Metal'],root,env,emit);verify_executable(exe);report['stages'][stage]='passed'
            stage='metal_compile'
            shader=job/'probe.metal';shader.write_text('#include <metal_stdlib>\nusing namespace metal;\nkernel void fusion_probe(device uint *out [[buffer(0)]], uint i [[thread_position_in_grid]]) {out[i]=i+1;}\n',encoding='utf-8')
            air=job/'probe.air';lib=job/'probe.metallib'
            command([t['metal'],'-target','air64-apple-ios'+t['metal_target'],'-c',shader,'-o',air],root,env,emit)
            if not air.is_file() or air.stat().st_size==0:raise BuildError('Metal compiler produced no AIR')
            report['stages'][stage]='passed';stage='metal_link'
            command([t['metallib'],air,'-o',lib],root,env,emit)
            if not lib.is_file() or lib.stat().st_size<4:raise BuildError('Metal linker produced no library')
            with lib.open('rb') as rf:
                if rf.read(4)!=b'MTLB':raise BuildError('Metal output does not have MTLB header')
            report['stages'][stage]='passed';report['status']='toolchain_preflight_passed';emit('[PASS] Actual toolchain probes passed; no game or device was tested.')
            # Check the real shipped shader separately. A failure must not prevent
            # ordinary game builds using the original CPU conversion route.
            try:
                fusion_shader=Path(__file__).resolve().parent.parent/'native'/'astc_fast.metal'
                fusion_air=job/'fusion-astc.air';fusion_lib=job/'fusion-astc.metallib'
                command([t['metal'],'-target','air64-apple-ios'+t['metal_target'],'-c',fusion_shader,'-o',fusion_air],root,env,emit)
                if not fusion_air.is_file() or fusion_air.stat().st_size==0:raise BuildError('Fusion ASTC AIR missing')
                command([t['metallib'],fusion_air,'-o',fusion_lib],root,env,emit)
                with fusion_lib.open('rb') as rf:
                    if rf.read(4)!=b'MTLB':raise BuildError('Fusion ASTC library header invalid')
                report['fusion_astc_shader']={'status':'compiled','gpu_execution_verified':False}
            except (BuildError,OSError,ValueError) as exc:
                report['fusion_astc_shader']={'status':'failed','error':str(exc),'gpu_execution_verified':False};emit('[WARN] Fusion ASTC shader check failed; original CPU route remains available.')
        except (BuildError,OSError,ValueError) as exc:
            report['stages'][stage]='failed';report['error']=str(exc);emit('[FAIL] '+stage+': '+str(exc))
        finally:dump_json(job/'preflight.json',report)
    return job,report
