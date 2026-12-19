"""Run each shipped background through the mobile texture bridge on the host."""
import ctypes
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'mobile'))
import backdrops


@unittest.skipUnless(shutil.which('c++') and sys.platform in ('linux', 'darwin'), 'host C++17 required')
class SceneTests(unittest.TestCase):
    def test_texture_core(self):
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder) / 'mobile.so'
            subprocess.run(['c++', '-std=c++17', '-O2', '-fPIC', '-shared', '-pthread', '-I', 'native',
                            'mobile/FusionMobileCore.cpp', 'native/runtime_texture.cpp', '-o', str(library)],
                           cwd=ROOT, check=True)
            core = ctypes.CDLL(str(library))
            self.assertEqual(core.nxfusion_mobile_core_test(), 3)
            decode = core.nxfusion_background
            decode.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
            frames = set()
            rgba = ctypes.create_string_buffer(320 * 128 * 4)
            for scene in backdrops.PALETTES:
                data = backdrops.texture(scene)
                self.assertNotEqual(decode(data, len(data)-1, rgba, len(rgba)), 0)
                self.assertNotEqual(decode(data, len(data), rgba, len(rgba)-1), 0)
                self.assertEqual(decode(data, len(data), rgba, len(rgba)), 0)
                self.assertEqual(set(rgba.raw[3::4]), {255})
                self.assertGreater(len(set(rgba.raw[0::4])), 32)
                frames.add(rgba.raw)
            self.assertEqual(len(frames), 4)
