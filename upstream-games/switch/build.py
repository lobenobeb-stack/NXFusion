"""Cross-build the original NROs and derive their exact NXFusion profiles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from fusioncore.mobile_core import MOVES

TITLES = ['Glow Grid', 'Tile Drift', 'Echo Pairs', 'Circuit Walk', 'Orbit Shift',
          'Input Monitor', 'Display Check']


def build(out):
    kit = Path(os.environ['DEVKITPRO']).resolve()
    nx = kit / 'libnx'
    tools = kit / 'tools/bin'
    gcc = kit / 'devkitA64/bin/aarch64-none-elf-gcc'
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    entries = []
    with tempfile.TemporaryDirectory() as tmp:
        guest = Path(tmp) / 'guest.s'
        guest.write_text('.text\n.global nx_guest\nnx_guest:\n' +
                         ''.join(f' .word 0x{word:08x}\n' for word in MOVES))
        for index, title in enumerate(TITLES):
            slug = title.lower().replace(' ', '-')
            elf, nacp = slug+'.elf', slug+'.nacp'
            nro = out / (slug+'.nro')
            subprocess.run([gcc, '-O2', '-Wall', '-Wextra', '-Werror', '-ffunction-sections',
                            '-fPIE', '-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft',
                            '-D__SWITCH__', f'-DAPP_ID={index}', f'-DAPP_TITLE="{title}"',
                            '-I', nx/'include', '-I', ROOT/'mobile', '-I', ROOT/'native',
                            '-specs='+str(nx/'switch.specs'), HERE/'main.c',
                            *([guest] if index < 5 else []), '-L', nx/'lib', '-lnx', '-lm',
                            '-o', elf], check=True, cwd=tmp)
            subprocess.run([tools/'nacptool','--create',title,'NXFusion','1.0.0',nacp],check=True,cwd=tmp)
            subprocess.run([tools/'elf2nro',elf,nro,'--nacp='+nacp],check=True,cwd=tmp)
            data = nro.read_bytes()
            if data[16:20] != b'NRO0' or not any(data[64:96]):
                raise ValueError('No NRO module ID')
            if index < 5 and struct.pack(f'<{len(MOVES)}I', *MOVES) not in data:
                raise ValueError('Missing original guest program')
            entries.append(dict(id=slug, name=title, version='1.0.0',
                                category='games' if index < 5 else 'apps',
                                format='nro', core='nxfusion', route='shared-source',
                                build_id=data[64:96].hex(), sha256=hashlib.sha256(data).hexdigest(),
                                size=len(data)))
            print(nro.name, len(data), entries[-1]['build_id'])
    return entries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    generated = build(args.out)
    generated.append(dict(id='bloxicon', name='Bloxicon', version='1.5.1-b12',
                          category='apps', format='nsp', core='nxfusion', route='inspect-only',
                          filename='Bloxicon-Switch-1.5.1-b12.nsp'))
    catalog = dict(schema=1, maintainer='NXFusion', platform='Nintendo Switch', profiles=generated)
    (args.out/'profiles.json').write_text(json.dumps(catalog, indent=2)+'\n')
