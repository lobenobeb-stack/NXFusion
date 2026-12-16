"""Desktop execution of bounded, authorized A64 regions and MOD0 modules."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .aot import translate_region
from .aot_code_ranges import reachable_ranges
from .aot_dynamic_next import translate_dynamic_auto
from .aot_image import MAX_FILE

FAULTS = {1: 'instruction budget exhausted', 2: 'invalid guest memory access',
          3: 'invalid guest branch target', 4: 'invalid runtime ABI',
          5: 'unsupported kernel operation', 6: 'unsupported floating-point operation'}


def read_module(path, limit):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f'Input exceeds {limit} bytes')
    return data


def execute(path, *, provider=None, raw=False, argument=0, budget=100000, kernel=False):
    if type(argument) is not int or not 0 <= argument < 2**64:
        raise ValueError('Expected an unsigned 64-bit input')
    if type(budget) is not int or not 1 <= budget <= 10000000:
        raise ValueError('Instruction budget must be between 1 and 10000000')
    if raw:
        if provider is not None:
            raise ValueError('Raw regions cannot import a provider')
        code = read_module(path, 16384)
        ranges = reachable_ranges(code, kernel=kernel, local_indirect=True)
        source = translate_region(code, kernel=kernel, code_ranges=ranges,
                                  local_indirect=True, fast_dispatch=True)
    else:
        inputs = [('main', read_module(path, MAX_FILE))]
        if provider is not None:
            inputs.append(('sdk', read_module(provider, MAX_FILE)))
        source = translate_dynamic_auto(inputs, kernel=kernel, fast_dispatch=True)

    compiler = shutil.which('clang++') or shutil.which('g++')
    if not compiler:
        raise RuntimeError('Install Clang++ or G++ with C++17 support')
    # Only generated code and checked integers enter the translation unit.
    driver = f"""
#include <cstdio>
int main() {{
    uint64_t result=0;
    int status=fusion_run(UINT64_C({argument}), UINT64_C({budget}), &result);
    if (status) return status;
    std::printf("%llu", static_cast<unsigned long long>(result));
    return 0;
}}
"""
    with tempfile.TemporaryDirectory(prefix='nxfusion-aot-') as tmp:
        root = Path(tmp)
        exe = root / ('guest.exe' if os.name == 'nt' else 'guest')
        cpp = root / 'guest.cpp'
        cpp.write_text(source + driver, encoding='utf-8')
        try:
            build = subprocess.run([compiler, '-std=c++17', '-O1', cpp, '-o', exe],
                                   cwd=root, capture_output=True, timeout=90)
            if build.returncode:
                raise RuntimeError('AOT compilation failed. ' +
                                   build.stderr.decode(errors='replace')[:1000])
            run = subprocess.run([exe], cwd=root, stdin=subprocess.DEVNULL,
                                 capture_output=True, timeout=10)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError('AOT compilation or execution timed out') from error
        if run.returncode:
            raise RuntimeError(FAULTS.get(run.returncode, f'Host exited with {run.returncode}'))
        if not run.stdout.isdigit() or len(run.stdout) > 20 or int(run.stdout) >= 2**64:
            raise RuntimeError('Invalid guest result')
        return int(run.stdout)
