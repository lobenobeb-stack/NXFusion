import importlib.util
import plistlib
import tempfile
import unittest
from pathlib import Path
import windows_setup as w
import package_macos as m


class PackagingTests(unittest.TestCase):
    def test_payload_copy_preserves_existing_state(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);src=root/'source';src.mkdir();dest=root/'dest';dest.mkdir()
            (dest/'state').mkdir();(dest/'state'/'settings').write_text('keep',encoding='utf-8')
            for name in w.FILES: (src/name).write_bytes(name.encode())
            self.assertEqual(w.install_payload(src,dest),dest/'install_nxfusion.py')
            self.assertEqual((dest/'state'/'settings').read_text(encoding='utf-8'),'keep')
            self.assertEqual((dest/'nxfusion.png').read_bytes(),b'nxfusion.png')

    def test_incomplete_payload_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);src=root/'source';src.mkdir();dest=root/'dest'
            with self.assertRaisesRegex(RuntimeError,'Incomplete installer'): w.install_payload(src,dest)
            self.assertFalse(dest.exists())

    def test_macos_bundle(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'orion').mkdir();(root/'release').mkdir()
            for name in m.FILES: (root/'orion'/name).write_bytes(name.encode())
            (root/'release/macos_launcher.sh').write_bytes(b'#!/bin/bash\nexit 0\n')
            app=m.stage(root,root/'staging'); contents=app/'Contents'
            info=plistlib.loads((contents/'Info.plist').read_bytes())
            self.assertEqual(info['CFBundleExecutable'],'NXFusion')
            self.assertEqual(info['LSArchitecturePriority'],['arm64'])
            self.assertTrue((contents/'MacOS/NXFusion').is_file())
            self.assertEqual((contents/'Resources/payload/nxfusion.png').read_bytes(),b'nxfusion.png')

if __name__=='__main__': unittest.main()
