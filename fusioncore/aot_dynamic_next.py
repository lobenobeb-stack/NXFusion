"""Discover a strict subset of NSO MOD0 dynamic metadata; link bounded images.
This is not a general rtld, and does not translate code containing inline metadata.
"""
import struct
from .aot_image import parse_nso, need
from .aot_link_next import Module, link, symbol_name
from .aot_reloc import RELA, MAX_RELOCS, ABS64, GLOB_DAT, JUMP_SLOT, RELATIVE

DYN = struct.Struct('<qQ')
SYM = struct.Struct('<IBBHQQ')
# Only these tags have implemented semantics. Unknown tags fail closed.
ALLOWED = {2, 5, 6, 7, 8, 9, 10, 11, 20, 23, 0x6ffffff9}

def discover(name, raw):
    need(symbol_name(name), 'Invalid module name')
    image = parse_nso(raw, _allow_dynamic=True)
    ro = image.segments[1]
    so, sn, yo, yn = struct.unpack_from('<IIII', raw, 0x90)
    need(0 < sn <= len(ro.data) and so <= len(ro.data)-sn, 'Invalid dynstr extent')
    need(yn >= SYM.size and yn % SYM.size == 0 and yn//SYM.size <= MAX_RELOCS and yo <= len(ro.data)-yn, 'Invalid dynsym extent')
    need(so+sn<=yo or yo+yn<=so, 'Overlapping dynamic symbol and string tables')
    strings = ro.data[so:so+sn]; symbols = ro.data[yo:yo+yn]
    need(strings[0] == strings[-1] == 0 and symbols[:SYM.size] == bytes(SYM.size), 'Invalid null dynamic symbol/string')
    def span(off, size):
        need(type(off) is int and off>=0 and size>0, 'Invalid metadata address')
        at=image.base+off
        for seg in image.segments:
            delta=at-seg.at
            if 0<=delta<=len(seg.data) and size<=len(seg.data)-delta:
                return seg.data[delta:delta+size]
        need(False, 'Dynamic metadata outside initialized segments')
    need(len(image.text)>=8, 'Missing MOD0 pointer')
    modoff=struct.unpack_from('<I',image.text,4)[0]
    header=span(modoff, 28)
    need(header[:4]==b'MOD0','Missing MOD0 signature')
    dynoff=modoff+struct.unpack_from('<i',header,4)[0]
    need(dynoff%8==0,'Unaligned dynamic table')
    tags={}
    for i in range(128):
        tag,val=DYN.unpack(span(dynoff+i*DYN.size,DYN.size))
        if tag==0:
            need(val==0,'Invalid DT_NULL');break
        need(tag in ALLOWED and tag not in tags,'Unsupported or repeated dynamic tag')
        tags[tag]=val
    else:need(False,'Missing dynamic terminator')
    need(tags.get(5)==ro.at-image.base+so and tags.get(10)==sn and tags.get(6)==ro.at-image.base+yo and tags.get(11)==SYM.size,'Dynamic tables disagree with NSO header')
    def table(ptr, length, ent):
        if ptr not in tags and length not in tags:return b''
        need(ptr in tags and length in tags and tags.get(ent)==RELA.size,'Incomplete RELA metadata')
        n=tags[length];off=tags[ptr]
        need(n%RELA.size==0 and n<=MAX_RELOCS*RELA.size and off%8==0,'Invalid RELA extent')
        return span(off,n) if n else b''
    regular=table(7,8,9)
    if 23 in tags or 2 in tags or 20 in tags:
        need(tags.get(20)==7,'Only RELA PLT relocations supported')
        plt=table(23,2,9)
    else:plt=b''
    if regular and plt:
        need(tags[7]+len(regular)<=tags[23] or tags[23]+len(plt)<=tags[7], 'Overlapping RELA tables')
    if 0x6ffffff9 in tags:
        count=tags[0x6ffffff9]
        need(count<=len(regular)//RELA.size and all(info==RELATIVE for _,info,_ in list(RELA.iter_unpack(regular))[:count]),'Invalid RELACOUNT prefix')
    records=regular+plt
    need(len(records)<=MAX_RELOCS*RELA.size,'Too many relocations')
    referenced=set()
    for _,info,_ in RELA.iter_unpack(records):
        typ,sym=info&0xffffffff,info>>32
        need(typ in (ABS64,GLOB_DAT,JUMP_SLOT,RELATIVE),'Unsupported relocation type')
        if typ==RELATIVE:need(sym==0,'RELATIVE symbol must be zero')
        else:
            need(0<sym<len(symbols)//SYM.size,'Invalid relocation symbol index');referenced.add(sym)
    exports={};imports={}
    for idx,(stridx,info,other,shndx,value,size) in enumerate(SYM.iter_unpack(symbols)):
        if idx==0:continue
        # Only global DEFAULT-visible NOTYPE/OBJECT/FUNC symbols. Unused locals ignored.
        bind,kind=info>>4,info&15
        if bind==0 and idx not in referenced:continue
        need(bind==1 and kind in (0,1,2) and other==0 and shndx<0xff00,'Unsupported dynamic symbol binding/type/visibility')
        need(0<stridx<len(strings),'Invalid symbol name offset')
        end=strings.find(b'\0',stridx)
        need(end>stridx and end-stridx<=128,'Invalid dynamic symbol name')
        try:sname=strings[stridx:end].decode('ascii')
        except UnicodeError:need(False,'Non-ASCII symbol name')
        need(symbol_name(sname),'Unsupported symbol name')
        if shndx:
            need(sname not in exports and image.contains(image.base+value,max(1,size)),'Invalid or duplicate defined symbol')
            if kind == 2:
                need(value % 4 == 0 and value + max(4, size) <= len(image.text),
                     'Function symbol outside aligned module text')
            exports[sname]=value
        else:need(value==size==0,'Invalid undefined symbol')
        if idx in referenced:imports[idx]=sname
    return Module(name,raw,records,exports,imports,dynamic_metadata=True)

def link_dynamic(inputs):
    """Explicit ordered (name, NSO bytes) inputs; discover metadata and link only."""
    need(isinstance(inputs,(tuple,list)) and 1<=len(inputs)<=2,'Expected one or two modules')
    return link(tuple(discover(name,raw) for name,raw in inputs))


def translate_dynamic(inputs, code_ranges, *, kernel=False, fast_dispatch=False):
    """Translate explicitly identified code in discovered, bounded dynamic modules."""
    from .aot_link_next import translate_linked
    need(isinstance(inputs,(tuple,list)) and 1<=len(inputs)<=2,"Expected one or two modules")
    return translate_linked(tuple(discover(name,raw) for name,raw in inputs),kernel=kernel,code_ranges=code_ranges,fast_dispatch=fast_dispatch)


def translate_dynamic_reachable(name,raw,*,kernel=False,fast_dispatch=False):
    """One closed dynamic NSO, with automatic direct-flow code selection.

    Adjacent ADR/BR or ADR/BLR patterns use guarded local targets. No general
    indirect branch resolution, multi-module automatic linking, or commercial
    boot guarantee. Explicit translate_dynamic remains available for callers
    that have independently established indirect destinations.
    """
    from .aot_code_ranges import dynamic_reachable_ranges
    from .aot_link_next import translate_linked
    module=discover(name,raw)
    image=parse_nso(raw,_allow_dynamic=True)
    ranges=dynamic_reachable_ranges(module,image,kernel=kernel,local_indirect=True)
    return translate_linked((module,),kernel=kernel,code_ranges=(ranges,),fast_dispatch=fast_dispatch,local_indirect=True)


def translate_dynamic_auto(inputs, *, kernel=False, fast_dispatch=False):
    """Automatically select code for one/two bounded MOD0 modules.

    Infer only ADRP Xn; LDR Xn,[Xn,#imm]; BR/BLR Xn with an actual
    JUMP_SLOT relocation at the computed address. All other indirect
    jumps require the existing adjacent ADR pattern. Runtime guards
    reject any modification of the inferred destination.
    """
    from .aot_code_ranges import dynamic_reachable_ranges
    from .aot_link_next import translate_linked
    need(isinstance(inputs,(tuple,list)) and 1<=len(inputs)<=2,'Expected one or two modules')
    modules=tuple(discover(name,raw) for name,raw in inputs)
    linked=link(modules)
    entries=[set() for _ in modules]
    tables=[]
    for m,image in zip(modules,linked.images):
        data=image.segments[2]
        slots={}
        for offset,info,addend in RELA.iter_unpack(m.relocations):
            if info&0xffffffff==JUMP_SLOT:
                address=image.base+offset
                slots[address]=struct.unpack_from('<Q',data.data,address-data.at)[0]
        words=tuple(w for w, in struct.iter_unpack('<I',image.text))
        targets={}
        for index in range(2,len(words)):
            page,load,call=words[index-2:index+1]
            reg=(call>>5)&31
            if reg==31 or call&0xfffffc1f not in (0xd61f0000,0xd63f0000):continue
            if page&0x9f00001f!=0x90000000|reg or load&0xffc003ff!=0xf9400000|(reg<<5)|reg:continue
            imm=((page>>5&0x7ffff)<<2)|(page>>29&3)
            delta=(imm^(1<<20))-(1<<20)
            address=((image.base+(index-2)*4)&~4095)+delta*4096+((load>>10)&4095)*8
            if address not in slots:continue
            target=slots[address]
            for j,provider in enumerate(linked.images):
                if provider.base<=target<provider.base+len(provider.text):
                    entries[j].add(target-provider.base)
                    targets[index*4]=target
                    break
            else:need(False,'Imported call target outside module text')
        tables.append(targets)
    ranges=tuple(dynamic_reachable_ranges(m,image,kernel=kernel,local_indirect=True,
                    entries=tuple(sorted(entries[j])),imported=tables[j])
                 for j,(m,image) in enumerate(zip(modules,linked.images)))
    # Drop unreachable patterns, but keep every discovered call guard.
    tables=tuple({at:target for at,target in t.items() if any(a<=at<b for a,b in ranges[j])} for j,t in enumerate(tables))
    return translate_linked(modules,kernel=kernel,code_ranges=ranges,fast_dispatch=fast_dispatch,
                            local_indirect=True,_import_targets=tables)
