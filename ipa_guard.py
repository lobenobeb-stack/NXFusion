"""Validate the main executable's ARM64 device Mach-O metadata, without loading it."""
import struct
import zipfile
import plistlib
from pathlib import PurePosixPath


def inspect_macho(stream, size):
    header = stream.read(32)
    if len(header) != 32 or header[:4] != b'\xcf\xfa\xed\xfe':
        raise ValueError('Expected a thin little-endian 64-bit Mach-O executable')
    _, cpu, subtype, kind, count, length, _, _ = struct.unpack('<8I', header)
    if cpu != 0x0100000c or kind != 2:
        raise ValueError('Expected an ARM64 MH_EXECUTE device binary')
    if count > 65536 or length > min(size-32, 32*1024*1024) or count*8 > length:
        raise ValueError('Invalid Mach-O command bounds')
    commands = stream.read(length)
    if len(commands) != length:
        raise ValueError('Truncated Mach-O commands')
    offset = 0
    platforms = []
    for _ in range(count):
        if offset+8 > length:
            raise ValueError('Truncated Mach-O load command')
        cmd, n = struct.unpack_from('<II', commands, offset)
        if n < 8 or n % 8 or offset+n > length:
            raise ValueError('Invalid Mach-O load command size')
        if cmd == 0x32:
            if n < 24: raise ValueError('Invalid LC_BUILD_VERSION')
            platform, minos, sdk, tools = struct.unpack_from('<IIII', commands, offset+8)
            if 24+8*tools > n: raise ValueError('Invalid build-tool table')
            platforms.append((platform,minos,sdk))
        offset += n
    if offset != length or len(platforms) != 1 or platforms[0][0] != 2:
        raise ValueError('Expected exactly one iOS device LC_BUILD_VERSION; simulator/macOS rejected')
    def version(v): return f'{v>>16}.{(v>>8)&255}.{v&255}'
    return {'architecture':'arm64','cpu_subtype':subtype & 0xffffff,'platform':'iOS device','minimum_os':version(platforms[0][1]),'sdk':version(platforms[0][2]),'signing_verified':False}


def check_ipa(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate ZIP member names')
        for name in names:
            parts = PurePosixPath(name).parts
            if name.startswith('/') or '\\' in name or '..' in parts:
                raise ValueError('Unsafe ZIP member path')
        plists = [n for n in names if n.startswith('Payload/') and n.count('/') == 2 and n.endswith('.app/Info.plist')]
        if len(plists) != 1: raise ValueError('Expected exactly one main app plist')
        if archive.getinfo(plists[0]).file_size > 4*1024*1024: raise ValueError('Oversized Info.plist')
        info = plistlib.loads(archive.read(plists[0]))
        exe = info.get('CFBundleExecutable')
        if not isinstance(exe,str) or not exe or '/' in exe or '\\' in exe or exe in ('.','..'):
            raise ValueError('Invalid CFBundleExecutable')
        name = plists[0].rsplit('/',1)[0]+'/'+exe
        if name not in names: raise ValueError('Missing executable')
        with archive.open(name) as stream:
            return inspect_macho(stream, archive.getinfo(name).file_size)
