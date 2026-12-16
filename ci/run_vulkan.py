"""Compile a known SSA program and verify GPU or software Vulkan results."""
from pathlib import Path
import os
import struct
import subprocess
import tempfile
from fusioncore.shader import emit_compute

PROGRAM = {'ops': [
    {'id':'v1','op':'const','value':2},
    {'id':'v2','op':'const','value':1},
    {'id':'v3','op':'fma','a':'input','b':'v1','c':'v2'},
], 'result':'v3'}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        source = path/'fusion.comp'
        binary = path/'fusion.spv'
        source.write_text(emit_compute(PROGRAM, 'vulkan'))
        subprocess.run(['glslangValidator','-V',source,'-o',binary],check=True)
        words = [hex(x) for x, in struct.iter_unpack('<I', binary.read_bytes())]
        (path/'fusion_test_spirv.hpp').write_text(
            'const std::vector<uint32_t> fusion_test_spirv = {' + ','.join(words) + '};')
        exe = path/'test'
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-I',path,
                        'native/test_vulkan_compute.cpp','-lvulkan','-o',exe],check=True)
        subprocess.run([exe],check=True,timeout=60)


if __name__ == '__main__':
    main()
