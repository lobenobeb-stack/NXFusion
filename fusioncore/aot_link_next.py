"""Bounded, explicit two-NSO link stage for the original AOT runtime.
No host symbol lookup, dynamic-table discovery, TLS, or commercial game boot.
"""
from dataclasses import dataclass, replace
import re
import struct
from .aot_image import Image, PAGE, BASE, LIMIT, need, parse_nso, image_runtime
from .aot_reloc import RELA, MAX_RELOCS, ABS64, GLOB_DAT, JUMP_SLOT, RELATIVE

@dataclass(frozen=True)
class Module:
    name: str
    raw: bytes
    relocations: bytes = b''
    exports: dict | None = None  # symbol name -> module-relative address
    imports: dict | None = None  # ELF symbol index -> explicit name (may be local)
    dynamic_metadata: bool = False

@dataclass(frozen=True)
class Linked:
    images: tuple
    symbols: tuple  # immutable (name, address) tuples

    @property
    def segments(self):
        return tuple(s for image in self.images for s in image.segments)

    def view(self, index):
        # Each emitter sees its own code as the first segment, but can address
        # every mapped segment. Only code cases become dispatch destinations.
        first = self.images[index].segments
        return Image(first + tuple(s for j, i in enumerate(self.images) if j != index for s in i.segments))


def symbol_name(name):
    return isinstance(name, str) and re.fullmatch(r'[A-Za-z_.$][A-Za-z0-9_.$@]{0,127}', name) is not None


def link(modules):
    need(isinstance(modules, (tuple,list)) and 1 <= len(modules) <= 2, 'Expected one or two bounded NSO modules')
    images=[]; names=set(); exports={}; cursor=BASE; total=0
    for index,m in enumerate(modules):
        need(isinstance(m, Module) and symbol_name(m.name) and m.name not in names, 'Invalid or duplicate module name')
        names.add(m.name)
        image=parse_nso(m.raw,_allow_dynamic=m.dynamic_metadata)
        shift=cursor-image.base
        placed=Image(tuple(replace(s,at=s.at+shift) for s in image.segments))
        end=max(s.at+s.mapped for s in placed.segments)
        need(end<=LIMIT,'Linked modules exceed guest image arena')
        cursor=end;images.append(placed)
        total+=len(placed.text)//4
        need(total<=4096,'Linked instruction budget exceeded')
        table={} if m.exports is None else m.exports
        need(isinstance(table,dict) and len(table)<=MAX_RELOCS,'Invalid export table')
        for name,offset in table.items():
            need(symbol_name(name) and name not in exports,'Invalid or duplicate exported symbol')
            need(type(offset) is int and offset>=0 and placed.contains(placed.base+offset),'Export outside defining module')
            exports[name]=(index,placed.base+offset)
    results=[]
    for index,(m,image) in enumerate(zip(modules,images)):
        imports={} if m.imports is None else m.imports
        need(isinstance(imports,dict) and len(imports)<=MAX_RELOCS,'Invalid import table')
        for sym,name in imports.items():
            need(type(sym) is int and 0<sym<=0xffffffff and symbol_name(name) and name in exports,'Invalid or unresolved import')
        records=m.relocations
        need(isinstance(records,bytes) and len(records)%RELA.size==0 and len(records)<=MAX_RELOCS*RELA.size,'Invalid RELA table size')
        data=image.segments[2];writes={}
        for offset,info,addend in RELA.iter_unpack(records):
            at=image.base+offset;typ=info&0xffffffff;sym=info>>32
            need(at%8==0 and data.at<=at and at+8<=data.at+data.size,'Relocation destination outside aligned writable data')
            need(at not in writes,'Duplicate relocation destination')
            if typ==RELATIVE:
                need(sym==0,'RELATIVE requires symbol zero');owner=index;value=image.base+addend
            elif typ in (ABS64,GLOB_DAT,JUMP_SLOT):
                need(sym in imports,'Unresolved relocation symbol')
                owner,value=exports[imports[sym]];value+=addend
            else:need(False,'Unsupported AArch64 relocation')
            target=images[owner]
            need(0<=value<=0xffffffffffffffff and target.contains(value),'Relocation target outside defining module')
            if typ==JUMP_SLOT:
                need(value%4==0 and target.base<=value and value+4<=target.base+len(target.text),'Jump slot target is not aligned translated code')
            writes[at]=value
        if writes:
            end=max(len(data.data),max(at-data.at+8 for at in writes));buf=bytearray(data.data)
            buf.extend(b'\0'*(end-len(buf)))
            for at,value in writes.items():struct.pack_into('<Q',buf,at-data.at,value)
            image=replace(image,segments=(*image.segments[:2],replace(data,data=bytes(buf),bss=data.size-end)))
        results.append(image)
    return Linked(tuple(results),tuple(sorted((name,address) for name,(_,address) in exports.items())))


def translate_linked(modules, *, kernel=False, code_ranges=None, fast_dispatch=False, local_indirect=False, _import_targets=None):
    """Compile each closed text segment and combine checked dispatch cases.
    Direct branches remain intra-module; relocated indirect calls share State.
    Entry is the first instruction of the first module. Reject emitter drift.
    """
    from .aot import RUNTIME, translate_region, fast_dispatch_runtime
    from .aot_code_ranges import check_dynamic_ranges
    linked=link(modules);blocks=[];prefix=None
    need(code_ranges is None or (isinstance(code_ranges,(tuple,list)) and len(code_ranges)==len(modules)),"Expected ranges for each module")
    if _import_targets is not None:
        need(len(_import_targets)==len(modules) and code_ranges is not None,'Expected imported call targets per module')
        selected={linked.images[j].base+x for j,m in enumerate(modules) for x in check_dynamic_ranges(m,linked.view(j),code_ranges[j])}
        need(all(target in selected for table in _import_targets for target in table.values()),'Imported call target not selected code')
    footer='\ndefault:return budget?3:1;}}}\n' if fast_dispatch else '\ndefault:return 3;}}}\n'
    for i in range(len(linked.images)):
        view=linked.view(i)
        expected='#define FUSION_GUEST_BYTES 65536\n'+image_runtime(RUNTIME,view)
        if fast_dispatch:expected=fast_dispatch_runtime(expected)
        ranges=None if code_ranges is None else code_ranges[i]
        offsets=check_dynamic_ranges(modules[i],view,ranges)
        source=translate_region(view.text,kernel=kernel,paged_memory=True,_image=view,code_ranges=ranges,fast_dispatch=fast_dispatch,local_indirect=local_indirect,_import_targets=None if _import_targets is None else _import_targets[i])
        need(source.startswith(expected) and source.endswith(footer),'Unexpected AOT emitter layout')
        rows=source[len(expected):-len(footer)]
        # The compiler generates exactly one case per 4-byte instruction.
        pcs=[int(n) for n in re.findall(r'^case ([0-9]+):\{',rows,re.M)]
        need(pcs==[view.base+offset for offset in offsets],'Unexpected translated dispatch addresses')
        if prefix is None:prefix=expected
        blocks.append(rows)
    return prefix+'\n'.join(blocks)+footer
