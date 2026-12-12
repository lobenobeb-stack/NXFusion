"""Bounded single-NSO ELF64 RELA linker stage. No dynamic-table discovery.
Only guest offsets; no host symbol lookup, executable writes, or external modules.
"""
from dataclasses import replace
import struct
from .aot_image import Image, parse_nso, need

RELA = struct.Struct('<QQq')
MAX_RELOCS = 1024
ABS64, GLOB_DAT, JUMP_SLOT, RELATIVE = 257, 1025, 1026, 1027


def relocate(image, records, symbols=None):
    """Apply supplied ELF64 RELA bytes. r_offset and symbol values are module-relative.

    symbols maps positive ELF symbol indices to defined module-relative addresses.
    Resolve only addresses inside this loaded image; no TLS/IFUNC/weak imports.
    Immutable input: all validation occurs before a replacement Image is returned.
    """
    need(isinstance(image, Image), 'Expected validated image')
    need(isinstance(records, bytes) and len(records) % RELA.size == 0 and len(records) <= MAX_RELOCS * RELA.size, 'Invalid RELA table size')
    symbols = {} if symbols is None else symbols
    need(isinstance(symbols, dict) and len(symbols) <= MAX_RELOCS, 'Invalid symbol map')
    for idx, value in symbols.items():
        need(type(idx) is int and 0 < idx <= 0xffffffff and type(value) is int and value >= 0 and image.contains(image.base + value), 'Invalid defined symbol')
    data = image.segments[2]
    need(data.role == 'data', 'Missing writable segment')
    writes = {}
    for offset, info, addend in RELA.iter_unpack(records):
        typ, sym = info & 0xffffffff, info >> 32
        at = image.base + offset
        need(at % 8 == 0 and data.at <= at and at + 8 <= data.at + data.size, 'Relocation destination outside aligned writable data')
        need(at not in writes, 'Duplicate relocation destination')
        if typ == RELATIVE:
            need(sym == 0, 'RELATIVE relocation must have symbol zero')
            value = image.base + addend
        elif typ in (ABS64, GLOB_DAT, JUMP_SLOT):
            need(sym in symbols, 'Unresolved symbol')
            value = image.base + symbols[sym] + addend
            if typ == JUMP_SLOT:
                need(value % 4 == 0 and image.base <= value and value + 4 <= image.base + len(image.text), 'Jump slot target is not aligned translated code')
        else:
            need(False, 'Unsupported AArch64 relocation type')
        need(0 <= value <= 0xffffffffffffffff and image.contains(value), 'Relocation target outside loaded image')
        writes[at] = value
    if not writes:
        return image
    # BSS bytes are initialized to zero, and relocation writes can target BSS.
    end = max(len(data.data), max(at - data.at + 8 for at in writes))
    buf = bytearray(data.data)
    buf.extend(b'\0' * (end - len(buf)))
    for at, value in writes.items():
        struct.pack_into('<Q', buf, at-data.at, value)
    return replace(image, segments=(*image.segments[:2], replace(data, data=bytes(buf), bss=data.size-end)))


def translate_relocated_nso(raw, records, symbols=None, *, kernel=False):
    from .aot import translate_region
    image = relocate(parse_nso(raw), records, symbols)
    return translate_region(image.text, kernel=kernel, paged_memory=True, _image=image)
