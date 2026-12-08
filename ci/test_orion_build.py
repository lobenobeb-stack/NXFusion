import tempfile, unittest, zipfile, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import orion_build as b
class BuildTests(unittest.TestCase):
    def test_defaults(self): self.assertEqual(b.config({})[:3],('ios','auto','zip'))
    def test_invalid(self):
        for k,v in [('GAME_TITLE_ID','--bad'),('GAME_VERSION','../x'),('GAME_PROGRAM','-1'),('GAME_FORMAT','exe'),('GAME_SHA256','oops'),('TARGET_CHIP','fake')]:
            with self.subTest(k=k),self.assertRaises(ValueError): b.config({k:v})
    def test_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);args,out=b.arguments(p,p/'game',None,b.config({'TARGET_CHIP':'a15'}));self.assertIn('--env-file',args);self.assertIn('DM_NO_BC_ASTC=all',(p/'legacy.env').read_text());self.assertEqual(out.name,'nxfusion.ipa')
            args,out=b.arguments(p,p/'game',None,b.config({'TARGET_CHIP':'a15','BUILD_PLATFORM':'mac-app'}));self.assertNotIn('--env-file',args);self.assertEqual(out.suffix,'.app')
    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);z=p/'game.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('game/base.nsp',b'fixture')
            self.assertEqual(b.unpack(z,p/'extract'),p/'extract/game')
    def test_unsafe_zip(self):
        for name in ('../evil','/evil','game/prod.keys','C:/evil','game\\bad'):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as d:
                p=Path(d);z=p/'game.zip'
                # Write portable slash names, then patch both ZIP headers to preserve a raw backslash.
                safe_name=name.replace('\\','/')
                with zipfile.ZipFile(z,'w') as f:f.writestr(safe_name,b'x')
                if safe_name != name:
                    data=z.read_bytes(); old=safe_name.encode(); new=name.encode()
                    self.assertEqual(data.count(old),2)
                    z.write_bytes(data.replace(old,new))
                with self.assertRaises(ValueError):b.unpack(z,p/'extract')
    def test_windows_normalized_unsafe_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); z=p/'game.zip'
            with zipfile.ZipFile(z,'w') as f: f.writestr('game/bad',b'x')
            data=z.read_bytes(); self.assertEqual(data.count(b'game/bad'),2)
            z.write_bytes(data.replace(b'game/bad',b'game\\bad'))
            # Simulate Windows ZipInfo filename normalization on a POSIX test host.
            with patch.object(zipfile.os,'sep','\\'):
                with zipfile.ZipFile(z) as f:
                    i=f.infolist()[0]
                    self.assertEqual(i.filename,'game/bad')
                    self.assertEqual(i.orig_filename,'game\\bad')
                with self.assertRaisesRegex(ValueError,'Unsafe ZIP path'):
                    b.unpack(z,p/'extract')
            self.assertEqual(list((p/'extract').iterdir()),[])
    def test_nup_direct_and_package_folder(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);conf=b.config({'GAME_FORMAT':'nup','GAME_VERSION':'v0','GAME_TITLE_ID':'040013C00E930000'});args,_=b.arguments(p,p/'game.nup',None,conf);self.assertIn(str(p/'game.nup'),args);self.assertIn('v0',args)
            args,_=b.arguments(p,p/'game',p/'prod.keys',b.config({'GAME_FORMAT':'nsp'}));self.assertIn(str(p/'game'),args);self.assertIn('-k',args)
if __name__=='__main__':unittest.main()
