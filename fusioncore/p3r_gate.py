"""Experimental P3R build-specific matcher, designed to reuse upstream gate machinery.
This module is copied to dm/tools in an explicitly selected source fork. It never
patches a game directly. Only a unique, structurally verified match can be used.
"""
import struct

BUILD = 'd6c415c3d1ff71490b10784f46ec5c2a'
SITE = 0x1825f04


def match(img, text_end, ro_off, data_off, build_id, matcher, md):
    """Reuse the upstream PLT and store matcher, but not the option-string check.
    The upstream documented location may be the call or its return address.
    Fail closed if either the import or the paired size store cannot be verified.
    """
    fail = lambda why: (None, None, None, None, '[RED] P3R experiment: ' + why)
    if build_id.lower() != BUILD:
        return fail('build ID mismatch')
    if not SITE+4 <= text_end <= len(img) or not text_end <= ro_off <= data_off <= len(img):
        return fail('invalid module bounds')
    stubs = matcher.plt_stubs(img, text_end, matcher.ALLOCATE)
    candidates = []
    for site in (SITE-4, SITE):
        ins = struct.unpack_from('<I', img, site)[0]
        if ins >> 26 != 0x25:
            continue
        delta = (((ins & 0x3ffffff) ^ 0x2000000) - 0x2000000)*4
        if site+delta in stubs:
            candidates.append(site)
    if len(candidates) != 1:
        return fail('documented call/return site does not uniquely target AllocateAddressRegion')
    call = candidates[0]
    start = max(0, call-64)
    # The upstream scanner uses next(disasm(...)); a malformed instruction must
    # fail closed, not produce a partially accepted gate.
    try:
        got, why = matcher.size_store(img, call, start, md)
    except (StopIteration, IndexError, ValueError, struct.error) as e:
        return fail('cannot decode size-store sequence: '+type(e).__name__)
    if not got:
        return fail('paired size store not proven: '+str(why))
    off, reg, mov = got
    if not start <= off < call or off % 4 or not isinstance(reg,int) or not 0 <= reg <= 28 or reg == 18:
        return fail('unsupported gate location/register')
    if mov is not None and (not off < mov < call or mov % 4):
        return fail('invalid size-register propagation site')
    if reg != 1 and mov is None:
        return fail('cannot prove gate value reaches x1')
    decoded = list(md.disasm(img[off:off+4],off))
    if len(decoded)!=1 or decoded[0].mnemonic!='str':
        return fail('original gate instruction is not a relocatable store')
    return off,reg,mov,call,f'P3R experimental region gate at {off:#x}, AllocateAddressRegion call {call:#x}; device test required'


def find(img,text_end,ro_off,data_off,build_id,matcher):
    from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True
    return match(img,text_end,ro_off,data_off,build_id,matcher,md)
