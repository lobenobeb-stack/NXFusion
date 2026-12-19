import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("inspect_game", Path(__file__).with_name("inspect_game.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class InspectTests(unittest.TestCase):
    def test_catalog(self):
        self.assertIn("bloxicon", m.load_catalog())
    def test_nro(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.nro"
            h = bytearray(0x100)
            h[0x10:0x14] = b"NRO0"
            struct.pack_into("<II", h, 0x14, 0, len(h))
            struct.pack_into("<IIIIII", h, 0x20, 0, 0x80, 0x80, 0x40, 0xc0, 0x40)
            h[0x40:0x60] = bytes(range(32))
            path.write_bytes(h)
            result = m.inspect("2048-flagbrew", path)
            self.assertEqual(result["inspection"]["module_build_id"], bytes(range(32)).hex())
            self.assertFalse(result["gameplay_verified"])
            struct.pack_into("<I", h, 0x18, 0x200)
            path.write_bytes(h)
            with self.assertRaises(ValueError):
                m.inspect("2048-flagbrew", path)
    def test_nsp(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.nsp"
            names = b"sample.nca\0"
            header = struct.pack("<4sIII", b"PFS0", 1, len(names), 0)
            path.write_bytes(header + struct.pack("<QQII", 0, 3, 0, 0) + names + b"abc")
            result = m.inspect("bloxicon", path)
            self.assertEqual(result["inspection"]["entries"], [{"name": "sample.nca", "size": 3}])
            self.assertIsNone(result["inspection"]["title_id"])
            path.write_bytes(header + struct.pack("<QQII", 0, 4, 0, 0) + names + b"abc")
            with self.assertRaises(ValueError):
                m.inspect("bloxicon", path)

if __name__ == "__main__":
    unittest.main()
