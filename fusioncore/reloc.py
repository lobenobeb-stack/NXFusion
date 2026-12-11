"""Read-only MOD0/ELF64 relocation inventory for prepared NSO memory images.
No guest execution, imports are not bound, relocations are not written to game code.
"""
import struct
from collections import Counter

class RelocError(ValueError): pass

TYPES={0:'NONE',257:'ABS64',258:'ABS32',261:'PREL32',1025:'GLOB_DAT',1026:'JUMP_SLOT',1027:'RELATIVE',1028:'TLS_DTPMOD64',1029:'TLS_DTPREL64',1030:'TLS_TPREL64',1031:'TLSDESC',1032:'IRELATIVE'}
MAX_ENTRIES=2_000_000

def inventory(img, segments, bss=0):
    size=len(img)
    if size<8:return {'status':'no_mod0'}
    def unpack(fmt,off):
        n=struct.calcsize(fmt)
        if off<0 or off+n>size:raise RelocError('Read outside decoded image')
        return struct.unpack_from(fmt,img,off)
    mod=unpack('<I',4)[0]
    if mod>size-8 or img[mod:mod+4]!=b'MOD0':return {'status':'no_mod0'}
    ranges=[(s['virtual_offset'],s['virtual_offset']+s['size']) for s in segments]
    if ranges:ranges[-1]=(ranges[-1][0],ranges[-1][1]+bss)
    def mapped(off,n):return off>=0 and any(a<=off and off+n<=z for a,z in ranges)
    def table(off,n):
        if off<0 or n<0 or off+n>size or (n and not any(s['virtual_offset']<=off and off+n<=s['virtual_offset']+s['size'] for s in segments)):
            raise RelocError('Table outside a decoded segment')
    dyn=mod+unpack('<i',mod+4)[0];tags={}
    single={2,5,6,7,8,9,10,11,17,18,19,20,23,35,36,37}
    for i in range(4096):
        p=dyn+i*16;table(p,16);tag,value=unpack('<qQ',p)
        if tag==0:break
        if tag in single and tag in tags:raise RelocError('Duplicate dynamic tag')
        tags.setdefault(tag,value)
    else:raise RelocError('Unterminated dynamic table')
    counts=Counter();imports=Counter();slots=set();unknown=Counter();symbol_cache={};entries=0
    def symbol(index):
        if not index:return
        if index in symbol_cache:
            n=symbol_cache[index]
            if n:imports[n]+=1
            return
        if index>MAX_ENTRIES or any(x not in tags for x in (5,6,10,11)) or tags[11]!=24:raise RelocError('Invalid symbol table')
        off=tags[6]+index*24;table(off,24)
        name,info,other,shndx,value,ssize=unpack('<IBBHQQ',off)
        if shndx!=0:
            symbol_cache[index]=None;return
        if name>=tags[10]:raise RelocError('Symbol name out of range')
        table(tags[5],tags[10]);start=tags[5]+name;end=min(tags[5]+tags[10],start+4096)
        raw=bytes(img[start:end]);zero=raw.find(b'\0')
        if zero<0:raise RelocError('Unterminated import name')
        n=raw[:zero].decode('utf-8','replace')
        symbol_cache[index]=n
        if n:imports[n]+=1
    def slot(off,width=8):
        if len(slots)>=MAX_ENTRIES:raise RelocError('Relocation inventory budget exceeded')
        if off%min(width,8) or not mapped(off,width):raise RelocError('Relocation slot outside mapped image or misaligned')
        # Inspect starts only; do not claim full interval/write validation.
        if off in slots:raise RelocError('Duplicate relocation slot')
        slots.add(off)
    def rela(ptr,sz,ent):
        nonlocal entries
        if not sz:return
        if ent!=24 or sz%24 or sz//24>MAX_ENTRIES:raise RelocError('Invalid RELA table size')
        entries+=sz//24
        if entries>MAX_ENTRIES:raise RelocError('Aggregate RELA budget exceeded')
        table(ptr,sz)
        for at in range(ptr,ptr+sz,24):
            off,info,addend=unpack('<QQq',at);typ=info&0xffffffff;index=info>>32
            counts[TYPES.get(typ,f'UNKNOWN_{typ}')]+=1
            if typ not in TYPES:unknown[str(typ)]+=1;continue
            if typ==0:continue
            slot(off,4 if typ in (258,261) else 16 if typ==1031 else 8)
            symbol(index)
    if tags.get(18,0):raise RelocError('DT_REL (implicit addend) is not implemented')
    if tags.get(8,0):
        if 7 not in tags or 9 not in tags:raise RelocError('Incomplete RELA tags')
        rela(tags[7],tags[8],tags[9])
    if tags.get(2,0):
        if tags.get(20)!=7 or 23 not in tags:raise RelocError('Only RELA PLT tables are implemented')
        rela(tags[23],tags[2],24)
    if tags.get(35,0):
        n=tags[35];p=tags.get(36,-1)
        if tags.get(37)!=8 or n%8 or n//8>MAX_ENTRIES:raise RelocError('Invalid RELR size')
        table(p,n);base=None
        for at in range(p,p+n,8):
            word=unpack('<Q',at)[0]
            if not word&1:
                if base is not None and word<base:raise RelocError('Nonmonotonic RELR direct slot')
                slot(word);counts['RELR']+=1;base=word+8
            else:
                if base is None:raise RelocError('RELR bitmap before direct slot')
                for bit in range(1,64):
                    if word>>bit&1:slot(base+(bit-1)*8);counts['RELR']+=1
                base+=63*8
    return {'status':'inventoried_only','relocations':dict(sorted(counts.items())), 'unknown_types':dict(unknown),'import_count':len(imports),'imports':dict(sorted(imports.items())), 'slots':len(slots),'note':'Read-only inventory; symbols are not resolved and relocations are not applied.'}


def rebase_relative(img, segments, base, bss=0):
    """Materialize only RELATIVE and RELR into a private copy. No execution.

    Strict subset: reject all other non-NONE relocations, text/rodata writes,
    metadata overlap, out-of-image addends and integer overflow. Useful for
    original fixtures and staged runtime tests, not a general ELF loader.
    """
    if not isinstance(base,int) or not 0<=base<2**64 or base%4096:
        raise RelocError('Base must be an aligned uint64')
    if len(segments)!=3 or [s.get('name') for s in segments]!=['text','rodata','data']:
        raise RelocError('Expected three named NSO segments')
    prior=0
    for s in segments:
        a,n=s['virtual_offset'],s['size']
        if not isinstance(a,int) or not isinstance(n,int) or a<prior or n<0 or a+n>len(img):
            raise RelocError('Invalid segment layout')
        prior=a+n
    if not isinstance(bss,int) or bss<0 or prior+bss>512*1024*1024 or base+prior+bss>2**64:
        raise RelocError('Image address/size exceeds budget')
    summary=inventory(img,segments,bss)
    if summary['status']!='inventoried_only':raise RelocError('No MOD0 relocation table')
    if set(summary['relocations'])-{'NONE','RELATIVE','RELR'}:
        raise RelocError('Unimplemented symbol or relocation type; image not rebased')
    mod=struct.unpack_from('<I',img,4)[0];dyn=mod+struct.unpack_from('<i',img,mod+4)[0]
    tags={};metadata=[(mod,mod+8)]
    for i in range(4096):
        t,v=struct.unpack_from('<qQ',img,dyn+16*i)
        if not t:break
        tags[t]=v
    metadata.append((dyn,dyn+16*(i+1)))
    # Refuse symbol-bearing metadata in this deliberately narrow loader if its
    # extent cannot be established; also guard the relocation tables themselves.
    for ptr,sz in ((7,8),(23,2),(36,35),(5,10)):
        if tags.get(sz):metadata.append((tags[ptr],tags[ptr]+tags[sz]))
    if 6 in tags:
        raise RelocError('Symbol table present; narrow relative-only fixture loader refuses it')
    data_lo=segments[-1]['virtual_offset'];data_hi=prior+bss
    writes={}
    def add(off,addend):
        if off%8 or not data_lo<=off or off+8>data_hi:raise RelocError('Relative write outside data/BSS')
        if any(off<hi and off+8>lo for lo,hi in metadata):raise RelocError('Relative write overlaps metadata')
        if off in writes:raise RelocError('Duplicate relative write')
        if not 0<=addend<prior+bss or not any(s['virtual_offset']<=addend<s['virtual_offset']+s['size']+(bss if s is segments[-1] else 0) for s in segments):
            raise RelocError('Relative addend not in mapped image')
        value=base+addend
        if value>=2**64:raise RelocError('Relative value overflow')
        writes[off]=value
    for ptr,sz in ((7,8),(23,2)):
        if not tags.get(sz):continue
        for at in range(tags[ptr],tags[ptr]+tags[sz],24):
            off,info,a=struct.unpack_from('<QQq',img,at)
            if info==0:continue
            if info!=1027:raise RelocError('Unsupported RELA entry')
            add(off,a)
    def implicit(off):
        # BSS is logically zero, but no split data/BSS slots are accepted.
        if off+8<=len(img):return struct.unpack_from('<Q',img,off)[0]
        if off>=prior:return 0
        raise RelocError('Relative slot crosses file/BSS boundary')
    if tags.get(35):
        cursor=None
        for at in range(tags[36],tags[36]+tags[35],8):
            word=struct.unpack_from('<Q',img,at)[0]
            if not word&1:
                add(word,implicit(word));cursor=word+8
            else:
                for bit in range(1,64):
                    if word>>bit&1:
                        off=cursor+(bit-1)*8;add(off,implicit(off))
                cursor+=63*8
    output=bytearray(img[:prior]);output.extend(bytes(bss))
    for off,value in writes.items():struct.pack_into('<Q',output,off,value)
    return bytes(output),{'status':'relative_fixture_rebased','writes':len(writes),'base':base,'executed':False}
