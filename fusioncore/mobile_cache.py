"""Private, optional local cache of mobile C++ object files. No remote reads."""
import hashlib
import json
from pathlib import Path
import tempfile


def object_key(toolchain, command, inputs):
    h = hashlib.sha256()
    h.update(json.dumps([toolchain, list(map(str, command))], separators=(',', ':')).encode())
    for item in inputs:
        h.update(hashlib.sha256(item.name.encode()).digest())
        h.update(hashlib.sha256(item.read_bytes()).digest())
    return h.hexdigest()


def private_dir(path):
    path.mkdir(exist_ok=True, parents=True, mode=0o700)
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.owner() != Path.home().owner():
        raise ValueError("The local object cache requires a private, user-owned directory")


def restore(cache, key, target):
    entry = cache/(key+'.obj')
    try:
        if entry.is_symlink() or not entry.is_file() or not 64 < entry.stat().st_size <= 16*1024*1024:
            return False
        data = entry.read_bytes()
        if hashlib.sha256(data[64:]).hexdigest().encode() != data[:64]:
            return False
        target.write_bytes(data[64:])
        return True
    except OSError:
        return False


def persist(cache, key, source):
    if source.stat().st_size > 16*1024*1024-64:
        return
    data = source.read_bytes()
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
        output.write(hashlib.sha256(data).hexdigest().encode())
        output.write(data)
    Path(output.name).replace(cache/(key+'.obj'))
