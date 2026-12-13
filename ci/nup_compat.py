"""Compare original and Studio NUP output using an exact engine checkout and synthetic bytes."""
import hashlib
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from fusioncore.nup_stream import install


def compare(pack, work):
    raw = bytes(range(256)) * 12536
    compressed = b'NXFusion' * 458752
    from lz4.block import compress
    block = b'abc12345' * 512
    data = compress(block, store_size=False)
    lz4 = struct.pack('<4sIIIQQ', b'LZ4B', 12, 1, 0, 32, 32+len(data)) + data
    examples = [(b'a', raw, raw, 0), (b'b', compressed, pack.zstd.compress(compressed), 1),
                (b'c', block, lz4, 2), (b'd', b'', b'', 0)]
    # A real NUP v1 TOC with one base, one RomFS directory and four files.
    fields = []
    names = bytearray()
    for name in (b'romfs',) + tuple(item[0] for item in examples):
        fields.append((len(names), len(name)))
        names.extend(name)
    package = pack.PKG.pack(0x0100000000010000, 0, pack.NO_DIR, 0, 0, 0, 0, 0, 0, 0, 0)
    dirs = pack.DIR.pack(*fields[0], 0, len(examples), 0)
    slots = struct.pack('<4I', 1, 2, 3, 4)
    pool = pack.TOC.size + len(package) + len(dirs) + pack.FILE.size*len(examples) + len(slots)
    blob = (pack.SUPER.size + pool + len(names) + 15) & ~15
    payload = bytearray()
    records = bytearray()
    for field, (_, original, encoded, codec) in zip(fields[1:], examples):
        start = blob + len(payload) if encoded else 0
        records.extend(pack.FILE.pack(*field, len(original), start, len(encoded),
                                      hashlib.sha256(original).digest(), codec, 0, 0))
        payload.extend(encoded)
        payload.extend(bytes(-len(payload) % 16))
    toc = pack.TOC.pack(b'TOC\x01', 1, 1, len(examples), pool, len(names), 0)
    toc += package + dirs + records + slots + names
    head = pack.SUPER.pack(b'NUP\x01', pack.SUPER.size, 0, pack.SUPER.size, len(toc),
                           hashlib.sha256(toc).digest(), blob, blob+len(payload), 1, 0, bytes(16), bytes(32))
    fixture = work/'sample.nup'
    fixture.write_bytes(head + toc + bytes(blob-len(head)-len(toc)) + payload)
    reference = work/'original.img'
    result = work/'RomFS.img'
    with pack.Nup(fixture) as nup:
        pack.pack(nup, 0, reference)
        install(pack, work/'nup-resume'/'fixture')
        pack.pack(nup, 0, result)
        if reference.read_bytes() != result.read_bytes():
            raise RuntimeError('RomFS bytes differ from pinned output')
        if not pack.verified(nup, pack.entries(nup, 0), str(result)):
            raise RuntimeError('Pinned packer rejected Studio output')
        if pack.pack(nup, 0, result) != 'kept':
            raise RuntimeError('Pinned cache stamp was not reused')
        print('Byte equality and cache reuse passed', hashlib.sha256(result.read_bytes()).hexdigest())


if __name__ == '__main__':
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()/'scripts'))
    import pack_nup
    with TemporaryDirectory() as temp:
        compare(pack_nup, Path(temp))
