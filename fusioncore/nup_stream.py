"""Studio's resumable NUP image writer, loaded only in the build subprocess."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import stat
import sys
import time

CHUNK = 1 << 20


def checkpoint_path(base, manifest, pin):
    # Toolchain probes may change between launches. An image depends on the
    # input bytes and reader revision, independently of the compiler and SDK.
    identity = hashlib.sha256((pin + ':' + manifest['sha256']).encode()).hexdigest()
    return base / 'nup-resume' / identity


def blocks(stream, length):
    while length:
        data = stream.read(min(CHUNK, length))
        if not data:
            raise EOFError('Unexpected end of NUP or saved image')
        length -= len(data)
        yield data


def decode(pack, nup, index, source, skip):
    name, size, digest, start, stored, codec = nup.files[index]
    if codec == 0:
        if stored != size:
            raise pack.Error('Invalid raw NUP file size')
        source.seek(start + skip)
        yield from blocks(source, size - skip)
    elif codec == pack.LZ4B:
        # Retain the pinned decoder's offset table, bounds and block checks.
        yield from nup._lz4b_blocks(index)
    elif codec == 1:
        if pack.zstd is None:
            raise pack.Error('NUP needs backports.zstd. Run tool setup again.')
        source.seek(start)
        decoder = pack.zstd.ZstdDecompressor()
        try:
            for chunk in blocks(source, stored):
                if decoder.eof:
                    raise pack.Error('Extra data after NUP zstd frame')
                yield decoder.decompress(chunk, max_length=CHUNK)
                while not decoder.eof and not decoder.needs_input:
                    yield decoder.decompress(b'', max_length=CHUNK)
        except (pack.zstd.ZstdError, EOFError) as exc:
            raise pack.Error(f'Invalid NUP zstd stream for {name!r}: {exc}') from exc
        if not decoder.eof or decoder.unused_data:
            raise pack.Error('Incomplete or trailing NUP zstd data')
    else:
        raise pack.Error('Unsupported NUP codec')


class Progress:
    def __init__(self, total):
        self.total = total
        self.last = time.monotonic()
        self.position = 0

    def update(self, done, action, force=False):
        now = time.monotonic()
        if force or now - self.last >= 1:
            speed = max(0, done - self.position) / max(.001, now - self.last) / CHUNK
            print(f'[RomFS] {done}/{self.total} bytes | {action} | {speed:.1f} MiB/s', flush=True)
            self.position, self.last = done, now


def transfer(pack, nup, index, source, out, offset, saved, progress):
    name, size, expected, _, _, codec = nup.files[index]
    prefix = min(max(0, saved - offset), size)
    # Only raw files can seek directly to an uncompressed byte offset.
    if codec and prefix < size:
        prefix = 0
    base = offset - pack.romfs_image.HEAD.size
    while True:
        out.seek(offset)
        digest = hashlib.sha256()
        count = 0
        for data in blocks(out, prefix):
            digest.update(data)
            count += len(data)
            progress.update(base + count, 'Checking saved data')
        if prefix < size:
            out.seek(offset + prefix)
            for data in decode(pack, nup, index, source, prefix):
                count += len(data)
                if count > size:
                    raise pack.Error(f'Oversized NUP entry {name!r}')
                digest.update(data)
                out.write(data)
                progress.update(base + count, 'Unpacking')
        if count == size and digest.digest() == expected:
            return prefix
        if not prefix:
            raise pack.Error(f'NUP size or SHA-256 mismatch for {name!r}')
        # Corrupt checkpoint, or partial prefix that did not match the suffix.
        # Retry the entire entry once from the original package.
        prefix = 0
        progress.update(base, 'Rebuilding damaged entry', force=True)


@contextmanager
def open_checkpoint(path):
    for parent in (path.parent.parent, path.parent):
        parent.mkdir(exist_ok=True, mode=0o700)
        if parent.is_symlink() or getattr(parent, 'is_junction', lambda: False)():
            raise OSError('Unsafe NUP checkpoint directory')
    if path.is_symlink():
        raise OSError('Unsafe NUP checkpoint file')
    flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    with os.fdopen(os.open(path, flags, 0o600), 'r+b') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OSError('NUP checkpoint must be a private regular file')
        yield stream


def write_image(pack, nup, entries, dest, directory):
    image = pack.romfs_image
    offset = image.HEAD.size
    key = hashlib.sha256(nup.toc_sha + os.fsencode(Path(dest).name))
    for entry in entries:
        if entry[2]:
            continue
        size = nup.files[entry[1]][1]
        key.update(entry[1].to_bytes(8, 'little'))
        entry[3:5] = offset, size
        offset += size
    # Delay constructing the index until all file data has been streamed.
    table_size = sum(image.ENT.size + len(entry[0]) for entry in entries)
    path = directory / (key.hexdigest() + '.partial')
    total = offset - image.HEAD.size
    progress = Progress(total)
    with open_checkpoint(path) as out, open(nup.path, 'rb') as source:
        saved = out.seek(0, os.SEEK_END)
        needed = max(0, offset + table_size - saved)
        free = shutil.disk_usage(directory).free
        if free < needed:
            raise pack.Error(f'Insufficient space for {Path(dest).name}. Need {needed/2**30:.2f} GiB, '
                             f'{free/2**30:.2f} GiB free on the work drive.')
        out.seek(0)
        out.write(bytes(image.HEAD.size))
        reused = 0
        progress.update(0, 'Checking saved data' if saved > image.HEAD.size else 'Unpacking', True)
        for entry in entries:
            if not entry[2]:
                reused += transfer(pack, nup, entry[1], source, out, entry[3], saved, progress)
        header, table = image.layout(entries, offset)
        if len(header) != image.HEAD.size or len(table) != table_size:
            raise pack.Error('Unexpected RomFS layout from pinned packer')
        out.seek(offset)
        out.write(table)
        out.truncate()
        out.seek(0)
        out.write(header)
        out.flush()
        os.fsync(out.fileno())
    part = os.fspath(dest) + '.part'
    os.replace(path, part)
    progress.update(total, 'Verified', True)
    if reused:
        print(f'[Resume] Reused {reused:,} bytes after SHA-256 checks.', flush=True)
    return part


def install(pack, directory):
    original = pack.romfs_image.write

    def write(entries, dest, copy):
        nup = getattr(copy, '__self__', None)
        if isinstance(nup, pack.Nup) and copy == nup.copy:
            return write_image(pack, nup, entries, dest, Path(directory))
        return original(entries, dest, copy)

    pack.romfs_image.write = write


if __name__ == '__main__':
    # Apple launches the pinned script directly. Restore its normal import path
    # and argv before handing off to the existing compiler.
    directory = sys.argv[1]
    del sys.argv[:2]
    script = Path(sys.argv[0]).resolve()
    sys.path[0] = str(script.parent)
    import pack_nup
    install(pack_nup, directory)
    runpy.run_path(str(script), run_name='__main__')
