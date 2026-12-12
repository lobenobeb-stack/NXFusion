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
