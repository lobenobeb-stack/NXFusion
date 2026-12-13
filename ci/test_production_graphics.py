import subprocess
import tempfile
import unittest
from pathlib import Path
from fusioncore import production_graphics as g

RAW=(b'/* fixture */\nstatic inline void move_bl_row(int a) { (void)a; }\nuint64_t nvn_bl_offset(int b) { return b; }\n'
     + g.ROWS + b'\n}\nint nvn_deswizzle(void);\n')

class OverlayTest(unittest.TestCase):
    def test_patch(self):
        out=g.patch_source(RAW,expected=g.blob_id(RAW))
        self.assertIn(b'fusion_gob_row(bl, lin',out)
        self.assertEqual(out.count(b'fusion_gob_unpack('), 1)
        for changed in (RAW.replace(g.ROWS, b''), RAW.replace(g.ROWS, g.ROWS*2)):
            with self.assertRaises(ValueError):
                g.patch_source(changed, expected=g.blob_id(changed))
        self.assertIn(b'uint64_t nvn_bl_offset(int b)',out)
    def test_mismatch(self):
        with self.assertRaises(ValueError):g.patch_source(RAW)
    def test_multiple_anchor(self):
        raw=RAW+RAW
        with self.assertRaises(ValueError):g.patch_source(raw,expected=g.blob_id(raw))
    def test_variants(self):
        self.assertEqual(g.variant({})['mode'],'baseline')
        self.assertIsNotNone(g.variant({'NXFUSION_TEXTURE_ENGINE':'fusion'})['header_sha256'])
        with self.assertRaises(ValueError):g.variant({'NXFUSION_TEXTURE_ENGINE':'bad'})
    def test_isolated_overlay(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);root=base/'src';root.mkdir();job=base/'job';job.mkdir()
            subprocess.run(['git','init','-q',str(root)],check=True)
            source=root/g.SOURCE;source.parent.mkdir(parents=True);source.write_bytes(RAW)
            p3r=root/'dm/tools/patch_nso.py';p3r.parent.mkdir();p3r.write_text('original')
            g.git(root,'add','.');g.git(root,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','fixture')
            pin=g.git(root,'rev-parse','HEAD');report={}
            with g.engine(root,job,g.variant({'NXFUSION_TEXTURE_ENGINE':'baseline'}),report,pin=pin) as eng:self.assertEqual(eng,root.resolve())
            for p3r_active in (False,True):
                if p3r_active:
                    p3r.write_text('patched');(p3r.parent/'fusion_p3r_gate.py').write_text('gate');report['p3r_compatibility']={'fixture':True}
                with g.engine(root,job,g.variant({'NXFUSION_TEXTURE_ENGINE':'fusion'}),report,pin=pin,expected=g.blob_id(RAW)) as eng:
                    self.assertNotEqual(eng,root.resolve());self.assertTrue((eng/g.HEADER).is_file())
                    self.assertIn(b'fusion_gob_row(bl, lin',(eng/g.SOURCE).read_bytes())
                    self.assertEqual((eng/'dm/tools/patch_nso.py').read_text(),'patched' if p3r_active else 'original')
                    if p3r_active:self.assertEqual((eng/'dm/tools/fusion_p3r_gate.py').read_text(),'gate')
                self.assertFalse(eng.exists());self.assertEqual(source.read_bytes(),RAW);self.assertFalse((root/g.HEADER).exists())
    def test_baseline_symlinked_parent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);actual=p/'actual';actual.mkdir();alias=p/'alias'
            try:alias.symlink_to(actual,target_is_directory=True)
            except (OSError,NotImplementedError):self.skipTest('Directory symlinks unavailable')
            root=actual/'engine';root.mkdir();job=actual/'job';job.mkdir()
            g.git(root,'init','-q');g.git(root,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','--allow-empty','-m','fixture')
            pin=g.git(root,'rev-parse','HEAD');report={}
            with g.engine(alias/'engine',alias/'job',g.variant({}),report,pin=pin) as eng:
                self.assertEqual(eng,root.resolve())
                self.assertEqual(report['production_graphics']['mode'],'baseline')
            self.assertTrue(root.is_dir())
    def test_existing_header_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s=p/g.SOURCE;s.parent.mkdir(parents=True);s.write_bytes(RAW);(p/g.HEADER).write_text('keep')
            with self.assertRaises(ValueError):g.install(p,expected=g.blob_id(RAW))
            self.assertEqual(s.read_bytes(),RAW)

if __name__=='__main__':unittest.main()
