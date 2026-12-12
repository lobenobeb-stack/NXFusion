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
SHADERS = ('bc_decode.metal', 'bc_astc_solid.metal', 'astc_fast.metal')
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
            for name in SHADERS:
                source = ROOT / 'native' / name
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
            lib = dest / 'libfusion_graphics.dylib'
            lib.unlink(missing_ok=True)
            run('xcrun', '--sdk', sdk, 'clang++', '-target', triple, '-isysroot', sysroot,
                '-std=c++17', '-O2', '-fobjc-arc', '-dynamiclib',
                ROOT / 'native/runtime_metal.mm', ROOT / 'native/runtime_texture.cpp',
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
    validate(p.parse_args().out)
