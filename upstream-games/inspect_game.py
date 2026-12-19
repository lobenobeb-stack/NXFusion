"""Read-only local homebrew inventory; no extraction, decryption or execution."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

CATALOG = Path(__file__).with_name("catalog.json")
MAX_TABLE = 16 * 1024 * 1024

def load_catalog():
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    if data["schema"] != 1:
        raise ValueError("Unsupported catalog schema")
    rows = data["entries"]
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)) or any(not re.fullmatch(r"[a-z0-9-]+", i) for i in ids):
        raise ValueError("Invalid or duplicate catalog identifiers")
    return {row["id"]: row for row in rows}

def read_exact(f, size):
    result = f.read(size)
    if len(result) != size:
        raise ValueError("Truncated input")
    return result

def nro(f, length):
    f.seek(0)
    h = read_exact(f, 0x80)
    if h[0x10:0x14] != b"NRO0":
        raise ValueError("Invalid NRO magic")
    version, size = struct.unpack_from("<II", h, 0x14)
    if size < 0x80 or size > length:
        raise ValueError("Invalid NRO executable size")
    segments = []
    previous_end = 0
    for name, offset in (("text", 0x20), ("ro", 0x28), ("data", 0x30)):
        start, count = struct.unpack_from("<II", h, offset)
        if start + count > size or start < previous_end:
            raise ValueError("Invalid or overlapping NRO segment")
        previous_end = start + count
        segments.append({"name": name, "offset": start, "size": count})
    return {"format": "nro", "header_version": version,
            "module_build_id": h[0x40:0x60].hex(), "executable_size": size,
            "segments": segments, "title_id": None}

def nsp(f, length):
    f.seek(0)
    magic, count, strings, reserved = struct.unpack("<4sIII", read_exact(f, 16))
    table_size = count * 24 + strings
    if magic != b"PFS0" or reserved or not count or table_size > MAX_TABLE or 16 + table_size > length:
        raise ValueError("Invalid or oversized PFS0 directory")
    table = read_exact(f, table_size)
    names = table[count * 24:]
    data_offset = 16 + table_size
    entries = []
    seen = set()
    spans = []
    for i in range(count):
        offset, size, name_off, reserved = struct.unpack_from("<QQII", table, i * 24)
        end = names.find(b"\0", name_off)
        if reserved or end < 0 or offset + size > length - data_offset:
            raise ValueError("Invalid PFS0 entry")
        name = names[name_off:end].decode("utf-8")
        if not name or name in seen or "/" in name or "\\" in name or name in (".", ".."):
            raise ValueError("Invalid or duplicate PFS0 name")
        seen.add(name)
        if size:
            spans.append((offset, offset + size))
        entries.append({"name": name, "size": size})
    spans.sort()
    if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise ValueError("Overlapping PFS0 entries")
    return {"format": "nsp", "entries": entries, "title_id": None,
            "module_build_id": None, "identity_status": "package-only"}

def inspect(game_id, path):
    row = load_catalog()[game_id]
    path = Path(path)
    if not path.is_file():
        raise ValueError("Select a local regular file")
    fmt = path.suffix.lower().lstrip(".")
    if fmt not in ("nro", "nsp"):
        raise ValueError("Inspector currently accepts NRO and PFS0 NSP")
    with path.open("rb") as f:
        f.seek(0, 2)
        length = f.tell()
        data = (nro if fmt == "nro" else nsp)(f, length)
        f.seek(0)
        digest = hashlib.sha256()
        total = 0
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            total += len(chunk)
            digest.update(chunk)
        if total != length:
            raise ValueError("Input size changed during inspection")
    return {"schema": 1, "catalog_id": row["id"], "sha256": digest.hexdigest(),
            "size": length, "declared_format": fmt in row["formats"],
            "runtime_profile_generated": False, "gameplay_verified": False,
            "inspection": data}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    check = sub.add_parser("inspect")
    check.add_argument("game_id", choices=sorted(load_catalog()))
    check.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        result = list(load_catalog().values()) if args.command == "list" else inspect(args.game_id, args.path)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, struct.error) as exc:
        parser.exit(1, f"Inspection failed: {exc}\n")

if __name__ == "__main__":
    main()
