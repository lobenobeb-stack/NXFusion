"""Build-time, bounded A64 game port ABI for reversible 4 by 4 toggle puzzles."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from .aot import translate_region


def read_spec(path):
    if path.stat().st_size > 65536:
        raise ValueError("Board definition exceeds 64 KiB")
    spec = json.loads(path.read_bytes())
    if (not isinstance(spec, dict) or set(spec) != {'schema','slug','name','instructions','words'}
            or spec['schema'] != 1 or not isinstance(spec['slug'], str)
            or not re.fullmatch('[a-z][a-z0-9-]{0,39}', spec['slug'])):
        raise ValueError('Unsupported board definition')
    for key, size in [('name',40), ('instructions',240)]:
        value = spec[key]
        if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > size:
            raise ValueError('Invalid ' + key)
    words = spec['words']
    if (not isinstance(words, list) or not 1 <= len(words) <= 512 or
            not all(isinstance(w, str) and re.fullmatch('[0-9a-f]{8}', w) for w in words)):
        raise ValueError("Expected 1–512 A64 words in lowercase hexadecimal")
    return spec


def program(spec):
    raw = b''.join(struct.pack('<I', int(word, 16)) for word in spec['words'])
    key = hashlib.sha256(raw).hexdigest()
    runtime = translate_region(raw, fast_dispatch=True)
    # Only typed numeric instructions reach the compiler. Metadata stays in the plist.
    source = runtime.replace('int fusion_run(', 'int nxfusion_port_run(') + r'''
extern "C" int nxfusion_arcade_move(uint32_t game, uint64_t board,
                                   uint32_t tap, uint32_t other, uint64_t *out) {
    if (game || other || !out || tap >= 16 || board > 65535) return 4;
    uint64_t next = 0;
    const int status = nxfusion_port_run(board | (uint64_t(tap)<<48), 512, &next);
    if (status || next > 65535) return status ? status : 4;
    *out = next;
    return 0;
}
''' + (Path(__file__).resolve().parents[1]/'native/arcade_board.h').read_text()
    return source, key


def validate(source, compiler='c++'):
    # Replaying a scramble must always be reversible. Reject gates that depend
    # on the board state, nonterminating code and outputs outside the 16 cells.
    with tempfile.TemporaryDirectory() as folder:
        cpp = Path(folder)/'check.cpp'
        binary = Path(folder)/'check'
        cpp.write_text(source + r'''
int main() {
    for (unsigned tap=0; tap<16; ++tap) {
        uint64_t mask=0;
        if (nxfusion_arcade_move(0,0,tap,0,&mask) || !mask) return 1;
        for (unsigned board=0; board<65536; ++board) {
            uint64_t out=0;
            if (nxfusion_arcade_move(0,board,tap,0,&out) || out != (board ^ mask)) return 2;
        }
    }
    return 0;
}
''')
        subprocess.run([compiler, '-std=c++17', '-O2', cpp, '-o', binary], check=True, timeout=120)
        subprocess.run([binary], check=True, timeout=30)
