"""Check SPIR-V compilation of the GLSL and HLSL compute translations."""
from pathlib import Path
import subprocess
import tempfile
from fusioncore.shader import emit_compute
from tests.test_shader_desktop import PROGRAM


def main():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for backend in ('vulkan', 'd3d12'):
            flags = ['-D', '-e', 'main'] if backend == 'd3d12' else []
            for ir in [PROGRAM, {'ops':[], 'result':'input'}]:
                source = folder / 'shader.comp'
                source.write_text(emit_compute(ir, backend))
                binary = folder / 'shader.spv'
                subprocess.run(['glslangValidator', '-V', *flags, source, '-o', binary], check=True)
                if binary.read_bytes()[:4] != bytes.fromhex('03022307'):
                    raise ValueError('Missing SPIR-V header')
                binary.unlink()


if __name__ == '__main__':
    main()
