"""Compile the original NXFusion Metal kernels and runtime with both Apple SDKs.
No commercial game inputs. This is SDK validation, not device/gameplay certification.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHADERS = ('bc_decode.metal', 'bc_astc_solid.metal', 'astc_fast.metal', 'nvn_color.metal')
TARGETS = {'macosx': 'arm64-apple-macos26.6', 'iphoneos': 'arm64-apple-ios26.0'}


def run(*args):
    print('+', subprocess.list2cmdline([str(x) for x in args]), flush=True)
    subprocess.run([str(x) for x in args], check=True, timeout=600)


def capture(*args):
    return subprocess.check_output(args, text=True, timeout=60).strip()


def require_magic(path, magic):
    with path.open('rb') as stream:
        if stream.read(len(magic)) != magic:
            raise RuntimeError(f'Unexpected binary format: {path}')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_sources(dest):
    from fusioncore.nvn_gpu_patch import hook_source, shader_source
    from fusioncore.shader import emit_msl, emit_fragment_msl
    # Build exactly the MSL embedded in the pinned renderer, including its
    # BC interpolation rounding and the single-subset BC7 entry point.
    nvn = dest / 'nvn.metal'
    nvn.write_text(shader_source(), encoding='utf-8')
    compute = dest / 'scalar.metal'
    compute.write_text(emit_msl({'ops': [
        {'id': 'v1', 'op': 'load', 'slot': 3},
        {'id': 'v2', 'op': 'abs', 'a': 'input'},
        {'id': 'v3', 'op': 'sqrt', 'a': 'v2'},
        {'id': 'v4', 'op': 'fma', 'a': 'v3', 'b': 'v1', 'c': 'input'},
        {'id': 'v5', 'op': 'saturate', 'a': 'v4'},
        {'id': 'v6', 'op': 'texel', 'slot': 0, 'channel': 0},
        {'id': 'v7', 'op': 'add', 'a': 'v5', 'b': 'v6'},
        {'id': 'v8', 'op': 'const', 'value': 0},
        {'id': 'v9', 'op': 'lt', 'a': 'input', 'b': 'v8'},
        {'id': 'v10', 'op': 'sub', 'a': 'v8', 'b': 'v7'},
        {'id': 'v11', 'op': 'select', 'condition': 'v9', 'a': 'v10', 'b': 'v7'}],
        'result': 'v11'}), encoding='utf-8')
    fragment=dest / 'fragment.metal'
    fragment.write_text(emit_fragment_msl({'ops':[
        {'id':'v0','op':'texel','slot':0,'channel':0},
        {'id':'v1','op':'texel','slot':0,'channel':2},
        {'id':'v2','op':'texel','slot':0,'channel':1},
        {'id':'v3','op':'texel','slot':0,'channel':3},
        {'id':'v4','op':'const','value':1},
        {'id':'v5','op':'sub','a':'v4','b':'v0'}],
        'result':['v5','v1','v2','v3']}),encoding='utf-8')
    # Compile the inserted Objective-C code with the upstream C ABI. This
    # checks the hook independently of the game's profile and Metal 4 host.
    hook = dest / 'nvn-hook.m'
    hook.write_text("""#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <dispatch/dispatch.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern id<MTLDevice> g_dev;
extern uint32_t bc_soft_target(uint32_t, int *);
extern int bc_soft_out_block(uint32_t, const uint8_t *, uint8_t *, size_t);
#define MLOG(...) fprintf(stderr, __VA_ARGS__)
""" + hook_source(), encoding='utf-8')
    return nvn, compute, hook, fragment


def validate(out):
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise RuntimeError('Apple Silicon macOS runner required')
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {'sdk_validation_passed': False, 'gpu_execution_verified': False,
              'commercial_gameplay_verified': False, 'commit': capture('git', 'rev-parse', 'HEAD'),
              'xcode': capture('xcodebuild', '-version'), 'sdks': {}}
    path = out / 'apple-graphics-report.json'
    def save():
        path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    save()
    try:
        for sdk, triple in TARGETS.items():
            dest = out / sdk
            dest.mkdir(exist_ok=True)
            info = {'target': triple, 'sdk_version': capture('xcrun', '--sdk', sdk, '--show-sdk-version'),
                    'metal_version': capture('xcrun', '--sdk', sdk, 'metal', '--version'), 'outputs': {}}
            report['sdks'][sdk] = info
            save()
            nvn, compute, hook, fragment = generate_sources(dest)
            for source in [*(ROOT / 'native' / name for name in SHADERS), nvn, compute, fragment]:
                air = dest / (source.stem + '.air')
                library = dest / (source.stem + '.metallib')
                for stale in (air, library):
                    stale.unlink(missing_ok=True)
                run('xcrun', '--sdk', sdk, 'metal', '-c', source, '-o', air)
                run('xcrun', '--sdk', sdk, 'metallib', air, '-o', library)
                require_magic(library, b'MTLB')
                info['outputs'][library.name] = digest(library)
            # Compile AND link the original renderer-facing bridge, not just a dummy kernel.
            sysroot = capture('xcrun', '--sdk', sdk, '--show-sdk-path')
            run('xcrun', '--sdk', sdk, 'clang', '-target', triple, '-isysroot', sysroot,
                '-std=gnu11', '-fobjc-arc', '-fblocks', '-fsyntax-only', hook)
            info['nvn_hook_syntax_checked'] = True
            lib = dest / 'libfusion_graphics.dylib'
            lib.unlink(missing_ok=True)
            run('xcrun', '--sdk', sdk, 'clang++', '-target', triple, '-isysroot', sysroot,
                '-std=c++17', '-O2', '-fobjc-arc', '-dynamiclib',
                ROOT / 'native/runtime_metal.mm', ROOT / 'native/runtime_texture.cpp', ROOT / 'native/nvn_color.mm',
                ROOT / 'native/metal_cache091.mm', ROOT / 'native/metal_cached_texture092.mm',
                '-framework', 'Foundation', '-framework', 'Metal',
                '-Wl,-undefined,error', '-o', lib)
            require_magic(lib, bytes.fromhex('cffaedfe0c000001'))
            info['outputs'][lib.name] = digest(lib)
            save()
        report['sdk_validation_passed'] = True
    except Exception as exc:
        report['failure'] = str(exc)
        raise
    finally:
        save()
    print('Apple SDK graphics validation passed; GPU execution and gameplay not certified.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', default='dist/apple-graphics089')
    p.add_argument('--sources-only', action='store_true', help='Generate inputs for Metal execution tests')
    args = p.parse_args()
    if args.sources_only:
        directory = Path(args.out)
        directory.mkdir(parents=True, exist_ok=True)
        generate_sources(directory)
    else:
        validate(args.out)
