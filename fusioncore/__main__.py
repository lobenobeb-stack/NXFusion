import argparse
import hashlib
import json
import re
import struct
from pathlib import Path


def survey(path):
    """Inspect an already extracted, authorized NSO module, without modifying it."""
    path = Path(path)
    with path.open('rb') as f:
        h = f.read(256)
        if len(h) != 256 or h[:4] != b'NSO0':
            raise ValueError('Expected an extracted NSO0 executable module')
        flags = struct.unpack_from('<I', h, 12)[0]
        length = path.stat().st_size
        sizes = struct.unpack_from('<III', h, 0x60)
        segments = []
        prior_end = 0
        ranges = []
        for i, name in enumerate(('text', 'rodata', 'data')):
            offset, address, size = struct.unpack_from('<III', h, 0x10 + i * 0x10)
            stored = sizes[i] if flags & (1 << i) else size
            if size > 0x7fffffff or address % 4096 or address < prior_end or (i == 0 and address != 0):
                raise ValueError(f'Invalid {name} memory layout')
            if stored > size or (size and not stored) or (stored and (offset < 256 or offset + stored > length)):
                raise ValueError(f'Invalid {name} file range')
            if stored and any(offset < end and start < offset + stored for start, end in ranges):
                raise ValueError(f'Overlapping {name} file range')
            if stored:
                ranges.append((offset, offset + stored))
            prior_end = address + size
            segments.append(dict(name=name, virtual_offset=address, size=size, stored_size=stored, compressed=bool(flags & (1 << i))))
        digest = hashlib.sha256()
        f.seek(0)
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    return dict(build_id=h[0x40:0x60].hex(), sha256=digest.hexdigest(), segments=segments,
                bss_bytes=struct.unpack_from('<I', h, 0x3c)[0], file_bytes=length,
                status='surveyed_only', note='Header checks only; no decompression, translation or gameplay validation')


def diagnose(text):
    sdk = text.rfind('>>> nninitStartup')
    main = text.rfind('>>> nnMain')
    exit_pos = text.rfind('received svcExitProcess: graceful exit')
    alias = re.findall(r'alias[^\n]*?\(([0-9.]+) GB\)', text)
    red = sum('[RED]' in line for line in text.splitlines())
    if sdk >= 0 and exit_pos > sdk and main < sdk:
        state = 'startup_guest_exit'
        action = 'Inspect SDK allocation and Unreal address reservation diagnostics; do not suppress guest exit.'
    elif re.search(r'\b(?:jetsam|EXC_RESOURCE)\b', text, re.I):
        state = 'memory_limit_marker'
        action = 'Check the operating system termination report and actual memory usage.'
    elif main >= 0:
        state = 'guest_main_observed'
        action = 'Test graphics, audio, controls and save/reload on hardware.'
    else:
        state = 'inconclusive'
        action = 'Collect the complete latest boot log and matching build ID.'
    return dict(status=state, alias_gib=float(alias[-1]) if alias else None, red_lines=red,
                recommendation=action, playable_verified=False)


def main():
    p = argparse.ArgumentParser(description='NXFusion independent profile and diagnostic toolkit')
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('survey', help='Create an unverified, build-ID-specific profile candidate')
    s.add_argument('module', type=Path)
    s.add_argument('--title-id', required=True)
    s.add_argument('--name', required=True)
    s.add_argument('--version', required=True)
    s.add_argument('--out', type=Path, required=True)
    d = sub.add_parser('diagnose', help='Analyze guest logs locally without printing raw paths')
    d.add_argument('log', type=Path)
    b = sub.add_parser('prepare', help='Decode and validate extracted or unencrypted NUP ExeFS modules')
    b.add_argument('source', type=Path)
    b.add_argument('--title-id', required=True); b.add_argument('--version', required=True); b.add_argument('--out', type=Path, required=True)
    f = sub.add_parser('build-fork', help='Apple Silicon source-fork compilation (not independent runtime)')
    f.add_argument('source', type=Path); f.add_argument('--engine', type=Path, required=True)
    f.add_argument('--title-id', required=True); f.add_argument('--version', required=True); f.add_argument('--out', type=Path, required=True); f.add_argument('--keys', type=Path)
    runner = sub.add_parser('aot-run', help='Run a bounded ARM64 program on this desktop')
    runner.add_argument('source', type=Path)
    runner.add_argument('--raw', action='store_true')
    runner.add_argument('--provider', type=Path)
    runner.add_argument('--argument', type=lambda x: int(x, 0), default=0)
    runner.add_argument('--budget', type=int, default=100000)
    runner.add_argument('--kernel-events', action='store_true')
    aot = sub.add_parser('aot-source', help='Compile a small closed raw ARM64 instruction region to independent C++ source')
    aot.add_argument('source',type=Path);aot.add_argument('--out',type=Path,required=True);aot.add_argument('--kernel-events',action='store_true',help='Enable bounded single-threaded event SVC subset')
    aot.add_argument('--fast-dispatch',action='store_true',help='Use checked sequential instruction fallthrough')
    aot.add_argument('--reachable',action='store_true',help='Discover closed direct branches and guarded adjacent ADR indirect targets')
    da=sub.add_parser('aot-dynamic-reachable',help='Translate one bounded dynamic NSO with automatic direct-flow code selection')
    au=sub.add_parser('aot-auto-link',help='Translate one/two bounded extracted MOD0 NSOs with guarded imported calls');au.add_argument('source',type=Path);au.add_argument('--provider',type=Path);au.add_argument('--out',type=Path,required=True);au.add_argument('--fast-dispatch',action='store_true')
    da.add_argument('source',type=Path);da.add_argument('--out',type=Path,required=True);da.add_argument('--kernel-events',action='store_true');da.add_argument('--fast-dispatch',action='store_true')
    sm = sub.add_parser('smoke-ipa', help='Compile original ARM64 test into an iOS IPA; not a game')
    for opt in ('clang','linker','sdk','out'):sm.add_argument('--'+opt,type=Path,required=True)
    gpu = sub.add_parser('gpu-probe-ipa',help='Build original iPhone GPU diagnostic app; not a game')
    for opt in ('clang','linker','sdk','out'):gpu.add_argument('--'+opt,type=Path,required=True)
    t = sub.add_parser('texture',help='Decode linear BC1–BC5 blocks or offline ASTC encode BC1–BC3')
    t.add_argument('source',type=Path);t.add_argument('--format',choices=['bc1','bc2','bc3','bc4','bc5'],required=True);t.add_argument('--width',type=int,required=True);t.add_argument('--height',type=int,required=True);t.add_argument('--out',type=Path,required=True);t.add_argument('--astcenc',type=Path);t.add_argument('--srgb',action='store_true');t.add_argument('--native-decoder',type=Path,help='Explicitly selected compiled C++ fusion_texture helper')
    sh=sub.add_parser('shader-ir',help='Emit compute shader source or Metal fragment source from bounded IR');sh.add_argument('source',type=Path);sh.add_argument('--out',type=Path,required=True);sh.add_argument('--stage',choices=['compute','fragment'],default='compute')
    sh.add_argument('--backend', choices=['metal','vulkan','d3d12'], default='metal')
    mx=sub.add_parser('shader-maxwell-fragment',help='Translate a bounded extracted Switch 1 Maxwell block with explicit register bindings');mx.add_argument('source',type=Path);mx.add_argument('--bindings',type=Path,required=True);mx.add_argument('--out',type=Path,required=True)
    am=sub.add_parser('shader-ampere-fragment',help='Translate a bounded extracted Switch 2 Ampere block with explicit register bindings');am.add_argument('source',type=Path);am.add_argument('--bindings',type=Path,required=True);am.add_argument('--out',type=Path,required=True)
    es=sub.add_parser('engine-setup',help='Create a pinned local NXNative-derived development branch')
    es.add_argument('--dest',type=Path,required=True);es.add_argument('--from-checkout',type=Path)
    ei=sub.add_parser('engine-status',help='Inspect local runtime provenance');ei.add_argument('engine',type=Path)
    ec=sub.add_parser('engine-catalog',help='Read actual profiles from local runtime');ec.add_argument('engine',type=Path);ec.add_argument('--out',type=Path,required=True)
    pr=sub.add_parser('p3r-probe',help='Read-only diagnostic for Persona 3 Reload v262144');pr.add_argument('module',type=Path);pr.add_argument('--out',type=Path,required=True)
    pp=sub.add_parser('p3r-install-experiment',help='Install exact-build experimental source matcher into clean runtime branch');pp.add_argument('engine',type=Path);pp.add_argument('--module',type=Path,required=True);pp.add_argument('--out',type=Path,required=True)
    pc=sub.add_parser('p3r-check-experiment',help='Read-only candidate matcher check against the original executable');pc.add_argument('engine',type=Path);pc.add_argument('--module',type=Path,required=True);pc.add_argument('--out',type=Path,required=True)
    tp=sub.add_parser('toolchain-probe',help='Real standalone compiler/linker and optional Metal tool probes')
    for opt in ('clang','linker','out'):tp.add_argument('--'+opt,type=Path,required=True)
    for opt in ('metal','metallib'):tp.add_argument('--'+opt,type=Path)
    auto=sub.add_parser('toolchain-auto',help='Probe trusted LLVM folders and select a working iOS compiler/linker pair')
    auto.add_argument('--root',type=Path,action='append',required=True);auto.add_argument('--out',type=Path,required=True)
    at=sub.add_parser('astc-solid',help='Encode constant BC1–BC3 blocks into ASTC; reject mixed blocks');at.add_argument('source',type=Path);at.add_argument('--format',choices=['bc1','bc2','bc3'],required=True);at.add_argument('--width',type=int,required=True);at.add_argument('--height',type=int,required=True);at.add_argument('--out',type=Path,required=True)
    af=sub.add_parser('astc-fast',help='Experimental native linear BC1–BC3 to ASTC, with quality rejection')
    af.add_argument('source',type=Path);af.add_argument('--format',choices=['bc1','bc2','bc3'],required=True);af.add_argument('--width',type=int,required=True);af.add_argument('--height',type=int,required=True);af.add_argument('--encoder',type=Path,required=True);af.add_argument('--out',type=Path,required=True);af.add_argument('--max-error',type=int,default=24)
    av=sub.add_parser('astc-verify',help='Verify decoded ASTC against source BC using an installed Arm astcenc')
    av.add_argument('source',type=Path);av.add_argument('astc',type=Path);av.add_argument('--format',choices=['bc1','bc2','bc3'],required=True);av.add_argument('--width',type=int,required=True);av.add_argument('--height',type=int,required=True);av_dec=av.add_mutually_exclusive_group(required=True);av_dec.add_argument('--decoder',type=Path);av_dec.add_argument('--mesa',action='store_true');av.add_argument('--max-error',type=int,default=24)
    ws=sub.add_parser('windows-setup',help='Create a pinned local Windows source fork')
    ws.add_argument('--dest',type=Path,required=True);ws.add_argument('--from-checkout',type=Path);ws.add_argument('--gpu-astc',action='store_true',help='Prepare the reviewed optional GPU texture hook')
    wd=sub.add_parser('windows-doctor',help='Run native Windows dependency checks');wd.add_argument('engine',type=Path)
    wc=sub.add_parser('windows-catalog',help='Index actual Windows source profiles');wc.add_argument('engine',type=Path);wc.add_argument('--out',type=Path,required=True)
    ra=sub.add_parser('renderer-audit',help='Read-only audit of reviewed Windows NVN texture source')
    ra.add_argument('engine',type=Path);ra.add_argument('--out',type=Path)
    wp=sub.add_parser('windows-preflight',help='Compile and link with selected Windows iOS and Metal tools');wp.add_argument('engine',type=Path);wp.add_argument('--out',type=Path,required=True)
    rp=sub.add_parser('renderer-install-experiment',help='Install exact-revision experimental CPU ASTC improvement');rp.add_argument('engine',type=Path)
    rv=sub.add_parser('renderer-validate',help='Compile original and patched production CPU source and compare synthetic texture output')
    rv.add_argument('engine',type=Path);rv.add_argument('--out',type=Path,required=True);rv.add_argument('--compiler',type=Path);rv_dec=rv.add_mutually_exclusive_group();rv_dec.add_argument('--decoder',type=Path);rv_dec.add_argument('--mesa',action='store_true')
    ri=sub.add_parser('renderer-install-validated',help='Run independent CPU corpus validation before installing the exact renderer patch')
    ri.add_argument('engine',type=Path);ri.add_argument('--out',type=Path,required=True);ri.add_argument('--compiler',type=Path);ri_dec=ri.add_mutually_exclusive_group(required=True);ri_dec.add_argument('--decoder',type=Path);ri_dec.add_argument('--mesa',action='store_true')
    gc=sub.add_parser('windows-game-check',help='Check actual dump title, update, and executable build IDs against the installed profile');gc.add_argument('source',type=Path);gc.add_argument('--engine',type=Path,required=True);gc.add_argument('--title-id',required=True);gc.add_argument('--version',required=True)
    wb=sub.add_parser('windows-build',help='Compile locally via the pinned Windows runtime source fork')
    wb.add_argument('source',type=Path);wb.add_argument('--engine',type=Path,required=True);wb.add_argument('--title-id',required=True);wb.add_argument('--version',required=True);wb.add_argument('--out',type=Path,required=True);wb.add_argument('--keys',type=Path);wb.add_argument('--workers',type=int,default=1);wb.add_argument('--experimental',action='store_true');wb.add_argument('--gpu-astc',action=argparse.BooleanOptionalAction,default=None,help='Enable or disable GPU texture conversion on a reviewed hooked engine')
    gd=sub.add_parser('import-gpu-report',help='Match an iPhone synthetic diagnostic report to its original IPA')
    gd.add_argument('device_report',type=Path);gd.add_argument('--build-report',type=Path,required=True);gd.add_argument('--ipa',type=Path,required=True)
    va=sub.add_parser('verify-build',help='Check an IPA against its build report and read every ZIP member')
    va.add_argument('ipa',type=Path);va.add_argument('--report',type=Path,required=True)
    gp=sub.add_parser('gameplay-profile',help='Analyze actual NVN frame telemetry from a supplied capture')
    gp.add_argument('trace',type=Path);gp.add_argument('--metadata',type=Path,required=True);gp.add_argument('--log',type=Path);gp.add_argument('--warmup',type=int,default=120);gp.add_argument('--out',type=Path,required=True)
    gc2=sub.add_parser('gameplay-compare',help='Compare two matched NVN frame captures')
    gc2.add_argument('baseline',type=Path);gc2.add_argument('candidate',type=Path);gc2.add_argument('--baseline-metadata',type=Path,required=True);gc2.add_argument('--candidate-metadata',type=Path,required=True);gc2.add_argument('--warmup',type=int,default=120);gc2.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    try:
        if a.command=='aot-run':
            from .run_aot import execute
            result = execute(a.source, provider=a.provider, raw=a.raw, argument=a.argument,
                             budget=a.budget, kernel=a.kernel_events)
            print(json.dumps({'guest_x0': result, 'gameplay_verified': False}))
        elif a.command=='aot-source':
            from .aot import translate_region
            if a.source.stat().st_size>16384:raise ValueError('Region exceeds 16 KiB AOT budget')
            code=a.source.read_bytes()
            ranges=None
            if a.reachable:
                from .aot_code_ranges import reachable_ranges
                ranges=reachable_ranges(code,kernel=a.kernel_events,local_indirect=True)
            generated=translate_region(code,kernel=a.kernel_events,code_ranges=ranges,fast_dispatch=a.fast_dispatch,local_indirect=a.reachable)
            with a.out.open('x',encoding='utf-8') as f:f.write(generated)
            print(f'Generated independent C++ region: {a.out}. Not a complete game.')
        elif a.command=='aot-auto-link':
            from .aot_dynamic_next import translate_dynamic_auto
            from .aot_image import MAX_FILE
            inputs=[]
            for name,path in (('main',a.source),('sdk',a.provider)):
                if path is None:continue
                with path.open('rb') as f:raw=f.read(MAX_FILE+1)
                inputs.append((name,raw))
            source=translate_dynamic_auto(inputs,fast_dispatch=a.fast_dispatch)
            with a.out.open('x',encoding='utf-8') as f:f.write(source)
            print(f'C++ source: {a.out}')
        elif a.command=='aot-dynamic-reachable':
            from .aot_image import MAX_FILE
            from .aot_dynamic_next import translate_dynamic_reachable
            with a.source.open('rb') as f:raw=f.read(MAX_FILE+1)
            generated=translate_dynamic_reachable('main',raw,kernel=a.kernel_events,fast_dispatch=a.fast_dispatch)
            with a.out.open('x',encoding='utf-8') as f:f.write(generated)
            print(f'Generated bounded dynamic NSO C++ region: {a.out}. Not a complete game.')
        elif a.command=='import-gpu-report':
            from .gpu_probe import import_device_report
            report=import_device_report(a.build_report,a.device_report,a.ipa)
            print(json.dumps(report,indent=2))
            if report['status']!='reported_synthetic_pass':p.exit(2,'Diagnostic did not pass.\n')
        elif a.command=='verify-build':
            from .build import verify_build_artifact
            print(json.dumps(verify_build_artifact(a.ipa,a.report),indent=2))
        elif a.command in ('gameplay-profile','gameplay-compare'):
            from .gameplay_profile import profile,compare,load_metadata
            if a.command=='gameplay-profile':
                report=profile(a.trace,load_metadata(a.metadata),warmup=a.warmup,log=a.log)
            else:
                report=compare(a.baseline,load_metadata(a.baseline_metadata),a.candidate,load_metadata(a.candidate_metadata),warmup=a.warmup)
            with a.out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,allow_nan=False)
            print('Gameplay capture report:',a.out)
        elif a.command=='renderer-validate':
            from .renderer_validate import validate
            job,report=validate(a.engine,a.out,a.compiler,'mesa' if a.mesa else a.decoder)
            print('Renderer validation report:',job)
            if report['status']!='independent_cpu_corpus_passed':p.exit(2,'Independent CPU validation not passed. See report.\n')
        elif a.command=='renderer-install-validated':
            from .renderer_validate import validate_and_install
            job,report=validate_and_install(a.engine,a.out,a.compiler,'mesa' if a.mesa else a.decoder)
            print(json.dumps(report,indent=2))
        elif a.command=='renderer-install-experiment':
            from .runtime_patch import install
            print(json.dumps(install(a.engine),indent=2))
        elif a.command=='windows-preflight':
            from .windows_preflight import preflight
            job,report=preflight(a.engine,a.out)
            print(f'Preflight report: {job}')
            if report['status']!='toolchain_preflight_passed':p.exit(2,'Toolchain preflight failed.\n')
        elif a.command=='renderer-audit':
            from .renderer_audit import audit
            report=audit(a.engine)
            if a.out:
                with a.out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
            print(json.dumps(report,indent=2))
            if report['status'] not in ('reviewed_source_present','reviewed_experimental_patch_present'):p.exit(2,'Renderer source not verified. No changes applied.\n')
        elif a.command.startswith('windows-'):
            from . import windows_build as w
            if a.command=='windows-setup':print(json.dumps(w.setup(a.dest,a.from_checkout,gpu_astc=a.gpu_astc),indent=2))
            elif a.command=='windows-doctor':p.exit(w.doctor(a.engine))
            elif a.command=='windows-game-check':
                from .game_compat import audit
                w.status(a.engine);report=audit(a.engine,a.source,a.title_id,a.version);print(json.dumps(report,indent=2));p.exit(2 if report['blockers'] else 0)
            elif a.command=='windows-catalog':
                data=w.profiles(a.engine)
                with a.out.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2)
                print(f"{data['profile_count']} source profiles, not verified playable")
            else:print('Job report:',w.build(a.engine,a.source,a.title_id,a.version,a.out,a.keys,a.workers,a.experimental,gpu_astc=a.gpu_astc))
        elif a.command in ('p3r-install-experiment','p3r-check-experiment'):
            from .p3r_patch import install,preflight
            job,report=preflight(a.engine,a.module,a.out)
            print(f'Preflight report: {job}')
            if report['status']!='candidate_match_only':p.exit(2,'Candidate not verified; no source patch installed.\n')
            if a.command=='p3r-install-experiment':print(json.dumps(install(a.engine),indent=2))
        elif a.command=='toolchain-auto':
            from .autotools import select
            job,report=select(a.root,a.out)
            print(f'Selection report: {job}')
            if not report['selected']:p.exit(2,'No working pair; inspect selection report.\n')
        elif a.command=='toolchain-probe':
            from .toolprobe import probe
            job,report=probe(a.clang,a.linker,a.out,a.metal,a.metallib)
            print(f'Probe report: {job}')
            if report['status']=='blocked':p.exit(2,'Toolchain blocked; inspect report.\n')
        elif a.command=='astc-verify':
            from .astc_verify import verify, verify_mesa
            if max(a.source.stat().st_size,a.astc.stat().st_size)>32*1024*1024:raise ValueError('Texture exceeds prototype budget')
            args=(a.source.read_bytes(),a.astc.read_bytes(),a.width,a.height,a.format)
            report=verify_mesa(*args,a.max_error) if a.mesa else verify(*args,a.decoder,a.max_error)
            print(json.dumps(report,indent=2))
            if not report['passed']:p.exit(2,'Independent decoder error exceeds limit.\n')
        elif a.command=='astc-fast':
            from .astc_fast import transcode
            if a.source.stat().st_size>32*1024*1024:raise ValueError('Texture exceeds prototype budget')
            print(transcode(a.source.read_bytes(),a.width,a.height,a.format,a.encoder,a.out,a.max_error))
            print(f'Experimental ASTC output: {a.out}')
        elif a.command=='astc-solid':
            from .astc_solid import transcode_solid
            if a.source.stat().st_size>32*1024*1024:raise ValueError('Texture exceeds prototype budget')
            raw=transcode_solid(a.source.read_bytes(),a.width,a.height,a.format)
            with a.out.open('xb') as f:f.write(raw)
            print(f'Constant-block ASTC output: {a.out}')
        elif a.command in ('engine-setup','engine-status','engine-catalog','p3r-probe'):
            from .engine import setup,status,catalog,p3r_probe
            if a.command=='engine-setup':print(json.dumps(setup(a.dest,a.from_checkout),indent=2))
            elif a.command=='engine-status':print(json.dumps(status(a.engine),indent=2))
            elif a.command=='engine-catalog':
                result=catalog(a.engine)
                with a.out.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
                print(f"{result['profile_count']} profiles (not verified playable): {a.out}")
            else:print(f'Diagnostic saved: {p3r_probe(a.module,a.out)}')
        elif a.command == 'survey':
            if not re.fullmatch(r'[0-9A-Fa-f]{16}', a.title_id):
                raise ValueError('Title ID must be 16 hexadecimal digits')
            if not re.fullmatch(r'v[0-9]+', a.version):
                raise ValueError('Version must use v<number>, e.g. v262144')
            result = dict(schema=1, title_id=a.title_id.upper(), name=a.name, version=a.version,
                          main=survey(a.module), compatibility='untested', device_tests=[])
            with a.out.open('x', encoding='utf-8') as f:
                json.dump(result, f, indent=2)
                f.write('\n')
            print(f'Profile candidate saved: {a.out}')
        elif a.command in ('prepare','build-fork'):
            from .build import prepare, fork_build
            from .independent import prepare_input
            job = prepare_input(a.source,a.title_id,a.version,a.out) if a.command == 'prepare' else fork_build(a.engine,a.source,a.title_id,a.version,a.out,a.keys)
            print(f'Job report: {job}')
        elif a.command=='gpu-probe-ipa':
            from .gpu_probe import build_gpu_probe
            print(f'Job report: {build_gpu_probe(a.clang,a.linker,a.sdk,a.out)}')
        elif a.command=='smoke-ipa':
            from .iosbuild import build_smoke
            print(f'Job report: {build_smoke(a.clang,a.linker,a.sdk,a.out)}')
        elif a.command=='texture':
            from .texture import decode,transcode,decode_native
            from PIL import Image
            if a.source.stat().st_size>32*1024*1024:raise ValueError('Texture input exceeds prototype budget')
            data=a.source.read_bytes()
            if a.astcenc:transcode(data,a.width,a.height,a.format,a.astcenc,a.out,a.srgb,decoder=a.native_decoder)
            else:
                pixels=decode_native(data,a.width,a.height,a.format,a.native_decoder) if a.native_decoder else decode(data,a.width,a.height,a.format)
                with a.out.open('xb') as f:Image.frombytes('RGBA',(a.width,a.height),pixels).save(f,format='PNG')
            print(f'Texture output: {a.out}')
        elif a.command in ('shader-maxwell-fragment','shader-ampere-fragment'):
            if a.command=='shader-maxwell-fragment':
                from .maxwell_fragment import translate_fragment
            else:
                from .ampere_fragment import translate_fragment
            if a.source.stat().st_size>4096 or a.bindings.stat().st_size>8192:raise ValueError('GPU block or bindings exceed input limit')
            generated=translate_fragment(a.source.read_bytes(),json.loads(a.bindings.read_text(encoding='utf-8')))
            with a.out.open('x',encoding='utf-8') as f:f.write(generated)
            print(f'MSL source: {a.out}')
        elif a.command=='shader-ir':
            from .shader import emit_compute,emit_fragment_msl
            if a.source.stat().st_size>1024*1024:raise ValueError('Shader IR input too large')
            if a.stage == 'fragment' and a.backend != 'metal':
                raise ValueError('Fragment translation requires Metal')
            ir = json.loads(a.source.read_text())
            generated = emit_fragment_msl(ir) if a.stage == 'fragment' else emit_compute(ir, a.backend)
            with a.out.open('x',encoding='utf-8') as f:f.write(generated)
            language = {'metal':'MSL', 'vulkan':'GLSL', 'd3d12':'HLSL'}[a.backend]
            print(f'{language} source: {a.out}')
        else:
            print(json.dumps(diagnose(a.log.read_text(encoding='utf-8', errors='replace')), indent=2))
    except (OSError, ValueError, RuntimeError) as e:
        p.exit(2, f'Error: {e}\n')


if __name__ == '__main__':
    main()
