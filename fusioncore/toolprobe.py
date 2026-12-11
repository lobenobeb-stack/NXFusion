"""Independent real toolchain probe. A successful probe is not a game build."""
from pathlib import Path
import tempfile, struct, json, subprocess, hashlib
from .iosbuild import verify_arm64_object,tool_path
from .build import BuildError,dump_json

def run_cmd(cmd,log):
    cmd=list(map(str,cmd));log('[Probe] '+subprocess.list2cmdline(cmd))
    try:
        result=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=45,check=False)
    except subprocess.TimeoutExpired as e:raise BuildError(f'{Path(cmd[0]).name} probe timed out after 45 seconds') from e
    lines=result.stdout.splitlines()
    for line in lines:log(line)
    if result.returncode:raise BuildError(f'{Path(cmd[0]).name} failed with exit code {result.returncode}: '+' | '.join(lines[-8:]))

def verify_executable(path):
    with Path(path).open('rb') as f:
        h=f.read(32)
        if len(h)!=32:raise BuildError('Short Mach-O header')
        magic,cpu,sub,kind,n,sz,flags,res=struct.unpack('<8I',h)
        if (magic,cpu,kind)!=(0xfeedfacf,0x100000c,2) or sz>16*1024*1024 or n>sz//8:raise BuildError('Not an arm64 executable')
        data=f.read(sz)
    if len(data)!=sz:raise BuildError('Truncated commands')
    p=0;platforms=[];entry=False
    for i in range(n):
        if p+8>sz:raise BuildError('Truncated command')
        cmd,length=struct.unpack_from('<II',data,p)
        if length<8 or length%8 or p+length>sz:raise BuildError('Invalid command length')
        if cmd==0x32:
            if length<24:raise BuildError('Invalid build-version command')
            platforms.append(struct.unpack_from('<I',data,p+8)[0])
        elif cmd==0x25:
            if length<16:raise BuildError('Invalid version command')
            platforms.append(2)
        elif cmd in (0x24,0x2f,0x30):platforms.append(-1)
        if cmd==0x80000028 and length>=24:entry=True
        p+=length
    if p!=sz or not platforms or any(x!=2 for x in platforms) or not entry:raise BuildError('Not an iOS device executable with entry point')
    return True

def probe(clang,linker,out,metal=None,metallib=None,log=print):
    clang,linker=map(tool_path,(clang,linker));out=Path(out).resolve()
    if not clang.is_file() or not linker.is_file():raise BuildError('Select existing trusted compiler and linker')
    if bool(metal)!=bool(metallib):raise BuildError('Select both Metal compiler and metallib linker or neither')
    out.mkdir(parents=True,exist_ok=True);job=Path(tempfile.mkdtemp(prefix='toolchain-',dir=out))
    report={'compile':'not_run','link':'not_run','metal':'not_requested','commercial_game':False,'device_tested':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s):f.write(s+'\n');f.flush();log(s)
        def stage(key,action):
            try:action();report[key]='passed';emit('[PASS] '+key)
            except (OSError,ValueError,RuntimeError) as exc:report[key]='failed';report[key+'_error']=str(exc);emit('[FAIL] '+key+': '+str(exc))
        (job/'probe.c').write_text('int main(void) { return 0; }\n',encoding='utf-8')
        def compile_step():
            run_cmd([clang,'-target','arm64-apple-ios26.0','-ffreestanding','-c',job/'probe.c','-o',job/'probe.o'],emit);verify_arm64_object(job/'probe.o')
        def link_step():
            run_cmd([linker,'-arch','arm64','-platform_version','ios','26.0','26.0','-e','_main','-o',job/'probe',job/'probe.o'],emit);verify_executable(job/'probe')
        stage('compile',compile_step)
        if report['compile']=='passed':stage('link',link_step)
        if metal:
            def metal_step():
                m,l=map(tool_path,(metal,metallib))
                if not m.is_file() or not l.is_file():raise BuildError('Metal tools not found')
                src=Path(__file__).resolve().parent.parent/'native'/'bc_astc_solid.metal'
                run_cmd([m,'-c','-std=ios-metal3.0',src,'-o',job/'probe.air'],emit)
                run_cmd([l,job/'probe.air','-o',job/'probe.metallib'],emit)
                if (job/'probe.metallib').stat().st_size==0:raise BuildError('Empty Metal library')
            stage('metal',metal_step)
        if report['link']=='failed':
            err=report['link_error'].lower()
            if 'does not support linking for platform' in err or 'unknown platform' in err:
                report['link_diagnosis']='Selected Mach-O linker does not support the requested iOS target. Select a different, compatible ld64.lld distribution.'
            elif 'generic driver' in err:
                report['link_diagnosis']='The selected executable is generic LLD; select its ld64.lld entry point.'
            else:report['link_diagnosis']='Review linker output; do not bypass the platform check.'
            emit('[Diagnosis] '+report['link_diagnosis'])
        report['status']='passed_requested_probes' if report['compile']==report['link']=='passed' and report['metal'] in ('passed','not_requested') else 'blocked'
        dump_json(job/'toolchain-report.json',report)
    return job,report
