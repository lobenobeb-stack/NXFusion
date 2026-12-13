"""Explicit code selection for bounded AOT images; never infer arbitrary data as code."""
from .a64 import TranslationError


def code_offsets(length, ranges=None):
    if type(length) is not int or not 0 < length <= 16384 or length % 4:
        raise TranslationError('Invalid text size')
    if ranges is None:
        return tuple(range(0, length, 4))
    if not isinstance(ranges, (list, tuple)) or not 1 <= len(ranges) <= 4096:
        raise TranslationError('Expected ordered code ranges')
    result = []
    last = 0
    for item in ranges:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise TranslationError('Expected (start, end) code range')
        a, b = item
        if type(a) is not int or type(b) is not int or not last <= a < b <= length or a % 4 or b % 4:
            raise TranslationError('Invalid or overlapping code range')
        result.extend(range(a, b, 4))
        last = b
    if not result or result[0] != 0:
        raise TranslationError('Module entry must be selected code')
    return tuple(result)


def check_dynamic_ranges(module, image, ranges):
    """Exclude the known inline MOD0 pointer/header; caller identifies other data."""
    import struct
    offsets = code_offsets(len(image.text), ranges)
    if module.dynamic_metadata:
        if ranges is None or 4 in offsets:
            raise TranslationError('Dynamic module requires explicit ranges excluding MOD0 pointer')
        modoff = struct.unpack_from('<I', image.text, 4)[0]
        if any(modoff <= i < modoff + 28 for i in offsets):
            raise TranslationError('Selected code overlaps MOD0 header')
    return offsets


def local_adr_target(code, at, branch_word):
    """Recognize only ADR Xn, target; BR/BLR Xn at an adjacent PC.

    Returns a module-relative byte offset. The runtime must still compare
    the actual register value with the inferred target before dispatch.
    """
    import struct
    reg=(branch_word>>5)&31
    if at<4 or at+4>len(code) or reg==31:
        raise TranslationError('Indirect jump/call requires explicit code ranges')
    prev=struct.unpack_from('<I',code,at-4)[0]
    if prev&0x9f000000!=0x10000000 or prev&31!=reg:
        raise TranslationError('Indirect jump/call requires explicit code ranges')
    imm=((prev>>5&0x7ffff)<<2)|(prev>>29&3)
    delta=(imm^(1<<20))-(1<<20)
    target=at-4+delta
    if target<0 or target+4>len(code) or target%4:
        raise TranslationError('Local ADR indirect target outside aligned code')
    return target


def reachable_ranges(code, *, forbidden=(), kernel=False, local_indirect=False, entries=(), imported=None):
    """Discover a conservative direct-control-flow closure from byte offset 0.

    Direct branch families are traversed. The opt-in local ADR pattern
    additionally discovers a bounded indirect destination. Use the matching
    guarded emitter option for such ranges; general indirect branches still
    require explicit ranges. A reachable word is not proven code by analysis.
    """
    import struct
    if not isinstance(code,bytes):
        raise TranslationError('Expected immutable A64 text bytes')
    code_offsets(len(code))
    blocked=set()
    for a,b in forbidden:
        if type(a) is not int or type(b) is not int or a<0 or b<=a or a%4 or b%4:
            raise TranslationError('Invalid excluded range')
        blocked.update(range(a,min(b,len(code)),4))
    visited=set()
    indirect_sites=[]
    todo=[0,*entries]

    def signed(x,n):
        return (x^(1<<(n-1)))-(1<<(n-1))

    while todo:
        at=todo.pop()
        if at in visited:continue
        if at<0 or at+4>len(code) or at%4:
            raise TranslationError('Reachable control flow leaves the text region')
        if at in blocked:
            raise TranslationError('Reachable control flow enters excluded metadata')
        visited.add(at)
        w=struct.unpack_from('<I',code,at)[0]
        branch=w&0xfffffc1f
        if branch==0xd65f0000:
            if (w>>5)&31==31:raise TranslationError('Invalid return register')
            continue
        if branch in (0xd61f0000,0xd63f0000):
            if not local_indirect:raise TranslationError('Indirect jump/call requires explicit code ranges')
            if imported is not None and at in imported:
                indirect_sites.append(at)
            else:
                target=local_adr_target(code,at,w)
                indirect_sites.append(at)
                todo.append(target)
            if branch==0xd63f0000:todo.append(at+4)
            continue
        if kernel and w&0xffe0001f==0xd4000001 and (w>>5)&0xffff==7:
            continue
        if w&0x7c000000==0x14000000:
            todo.append(at+4*signed(w&0x3ffffff,26))
            if w>>31:todo.append(at+4) # BL: return continuation
            continue
        if w&0xff000010==0x54000000 or w&0x7e000000==0x34000000:
            todo.append(at+4*signed((w>>5)&0x7ffff,19))
        elif w&0x7e000000==0x36000000:
            todo.append(at+4*signed((w>>5)&0x3fff,14))
        todo.append(at+4)

    if any(at-4 not in visited or at-4 in blocked for at in indirect_sites):
        raise TranslationError('Indirect ADR predecessor is not selected code')
    if imported is not None and any(at in visited and at-8 not in visited for at in imported):
        raise TranslationError('Imported call address predecessor is not selected code')
    runs=[]
    for at in sorted(visited):
        if runs and runs[-1][1]==at:
            runs[-1]=(runs[-1][0],at+4)
        else:runs.append((at,at+4))
    return tuple(runs)


def dynamic_reachable_ranges(module,image,*,kernel=False,local_indirect=False,entries=(),imported=None):
    """Exclude the known MOD0 pointer and header before exploring code."""
    import struct
    if not module.dynamic_metadata:
        return reachable_ranges(image.text,kernel=kernel,local_indirect=local_indirect,entries=entries,imported=imported)
    if len(image.text)<8:raise TranslationError('Missing MOD0 pointer')
    modoff=struct.unpack_from('<I',image.text,4)[0]
    # A MOD0 in rodata is outside text. Only exclude its overlap with text,
    # rounding outward to instruction alignment.
    forbidden=[(4,8)]
    if modoff<len(image.text):
        forbidden.append((modoff&~3,(modoff+28+3)&~3))
    ranges=reachable_ranges(image.text,forbidden=forbidden,kernel=kernel,local_indirect=local_indirect,entries=entries,imported=imported)
    check_dynamic_ranges(module,image,ranges)
    return ranges
