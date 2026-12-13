"""Bounded NSO0 loader for self-contained A64 translation fixtures, not a dynamic linker."""
from dataclasses import dataclass
import hashlib
import struct
from pathlib import Path
from .a64 import TranslationError

PAGE = 4096
BASE = PAGE
LIMIT = 8 * PAGE # leave page 8 guarded and pages 9–15 for stack
MAX_FILE = 128 * 1024


def need(ok, message):
    if not ok:
        raise TranslationError(message)


def lz4_block(raw, size):
    """Bounded raw LZ4 block; consume exact input and enforce declared output."""
    out = bytearray(); i = 0
    def length(n):
        nonlocal i
        if n == 15:
            while True:
                need(i < len(raw), 'Truncated LZ4 length')
                x = raw[i]; i += 1; n += x
                need(n <= size, 'LZ4 output budget exceeded')
                if x != 255: break
        return n
    while i < len(raw):
        token = raw[i]; i += 1
        n = length(token >> 4)
        need(n <= len(raw)-i and n <= size-len(out), 'Invalid LZ4 literal length')
        out.extend(raw[i:i+n]); i += n
        if i == len(raw):
            need(len(out) == size, 'LZ4 output size mismatch')
            return bytes(out)
        need(i+2 <= len(raw), 'Truncated LZ4 offset')
        off = raw[i] | raw[i+1]<<8; i += 2
        need(0 < off <= len(out), 'Invalid LZ4 match offset')
        n = length(token & 15)+4
        need(n <= size-len(out), 'LZ4 match exceeds output budget')
        for _ in range(n): out.append(out[-off])
    raise TranslationError('Missing LZ4 final literal sequence')

@dataclass(frozen=True)
class Segment:
    role: str
    at: int
    data: bytes
    bss: int = 0
    @property
    def size(self): return len(self.data)+self.bss
    @property
    def mapped(self): return (self.size+PAGE-1)//PAGE*PAGE

@dataclass(frozen=True)
class Image:
    segments: tuple
    @property
    def text(self): return self.segments[0].data
    @property
    def base(self): return self.segments[0].at
    def contains(self, address, size=1):
        return any(s.at <= address and size <= s.size-(address-s.at) for s in self.segments)


def parse_nso(raw, *, _allow_dynamic=False):
    need(isinstance(raw, bytes) and 256 <= len(raw) <= MAX_FILE, 'Invalid NSO input size')
    need(raw[:4] == b'NSO0', 'Expected NSO0 module')
    version,reserved,flags = struct.unpack_from('<III',raw,4)
    need(version == reserved == 0 and flags & ~63 == 0, 'Unsupported NSO version or flags')
    # Dynamic symbol/string tables are outside this closed-module translator.
    need(_allow_dynamic or not any(raw[0x90:0xa0]), 'Dynamic linking is not supported')
    stored = struct.unpack_from('<III',raw,0x60)
    bss = struct.unpack_from('<I',raw,0x3c)[0]
    segments=[]; file_spans=[]
    for j,role in enumerate(('text','rodata','data')):
        off,mem,n = struct.unpack_from('<III',raw,0x10+16*j)
        extra=bss if j==2 else 0
        at=BASE+mem
        need(mem%PAGE==0 and at>=BASE and at<LIMIT, 'Invalid NSO segment address')
        need(0<n<=LIMIT-at and extra<=LIMIT-at-n, 'NSO segment exceeds arena')
        need(j!=0 or (mem==0 and n%4==0 and n<=16384), 'Unsupported text layout')
        count=stored[j] if flags & (1<<j) else n
        need(flags & (1<<j) or stored[j]==n, 'Stored segment size mismatch')
        need(0<count<=MAX_FILE and 256<=off<=len(raw) and count<=len(raw)-off, 'Invalid NSO file span')
        need(all(off+count<=a or off>=b for a,b in file_spans), 'Overlapping NSO file segments')
        file_spans.append((off,off+count))
        chunk=raw[off:off+count]
        if flags & (1<<j): chunk=lz4_block(chunk,n)
        if flags & (8<<j):
            need(hashlib.sha256(chunk).digest()==raw[0xa0+32*j:0xc0+32*j], 'NSO segment hash mismatch')
        seg=Segment(role,at,chunk,extra)
        need(seg.mapped<=LIMIT-at and all(at+seg.mapped<=s.at or at>=s.at+s.mapped for s in segments), 'Overlapping NSO mapped pages')
        segments.append(seg)
    return Image(tuple(segments))


def read_nso(path):
    with Path(path).open('rb') as f: raw=f.read(MAX_FILE+1)
    return parse_nso(raw)


def translate_nso(raw, *, kernel=False):
    from .aot import translate_region
    image=parse_nso(raw)
    return translate_region(image.text,kernel=kernel,paged_memory=True,_image=image)


OLD_MAP='''            // Page 0 and page 8 are guard pages; page 1 is read-only.
            vm.map(mem,4096,4096,read_access);
            vm.map(mem,8192,24576,read_write);
            vm.map(mem,36864,28672,read_write);'''


def image_runtime(runtime,image):
    need(runtime.count(OLD_MAP)==1 and runtime.count('    uint64_t pc=0;')==1, 'Unsupported AOT runtime map')
    rows=['            // Isolated NSO image; guard pages stay unmapped.']
    for s in image.segments:
        rows.append(f'            vm.map(mem,{s.at},{s.mapped},read_write);')
        # Initialize via host-owned bounded byte array; no guest host pointers.
        rows.append('            { static const uint8_t data[]={'+','.join(str(b) for b in s.data)+'};')
        rows.append(f'              for(unsigned i=0;i<sizeof(data);++i)mem[{s.at}+i]=data[i]; }}')
        if s.role!='data': rows.append(f'            vm.protect({s.at},{s.mapped},read_access);')
    rows.append('            vm.map(mem,36864,28672,read_write);')
    return runtime.replace(OLD_MAP,'\n'.join(rows),1).replace('    uint64_t pc=0;','    uint64_t pc='+str(image.base)+';',1)


def emit_pc_relative(w,pc,image):
    """ADR/ADRP and integer LDR literal in image mode only."""
    rd=w&31
    if w&0x1f000000==0x10000000:
        imm=((w>>5&0x7ffff)<<2)|(w>>29&3);imm=(imm^(1<<20))-(1<<20)
        page=bool(w&(1<<31));target=(pc&~4095)+imm*4096 if page else pc+imm
        need(image.contains(target), 'PC-relative target outside mapped image')
        return f's.write({rd},UINT64_C({target}),64);'
    if w&0x3f000000==0x1c000000:
        opc=w>>30;need(opc!=3,'Reserved SIMD literal width')
        imm=w>>5&0x7ffff;imm=(imm^(1<<18))-(1<<18)
        target=pc+imm*4;size=4<<opc
        need(image.contains(target,size),'SIMD literal load outside initialized image')
        return (f'if(!s.vm.allowed({target},{size},fusion_guest::read_access))return 2;'
                f's.vec.load({rd},s.mem+{target},{size});')
    if w&0x3f000000==0x18000000:
        opc=w>>30;need(opc!=3,'Unsupported literal prefetch')
        imm=w>>5&0x7ffff;imm=(imm^(1<<18))-(1<<18)
        target=pc+imm*4;size=8 if opc==1 else 4
        need(image.contains(target,size),'Literal load outside initialized image')
        value='fusion_guest::sign_extend(value,4)' if opc==2 else 'value'
        return (f'uint64_t value=0;if(!s.vm.allowed({target},{size},fusion_guest::read_access)||'
                f'!fusion_guest::read(s.mem,sizeof(s.mem),{target},{size},value))return 2;'
                f's.write({rd},{value},{32 if opc==0 else 64});')
    return None
