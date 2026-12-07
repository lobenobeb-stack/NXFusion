import io, struct, unittest, tempfile, zipfile, plistlib, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ipa_guard import inspect_macho, check_ipa

def macho(cpu=0x0100000c,platform=2,kind=2):
    cmd=struct.pack('<6I',0x32,24,platform,26<<16,27<<16,0)
    return struct.pack('<8I',0xfeedfacf,cpu,0,kind,1,len(cmd),0,0)+cmd

class Tests(unittest.TestCase):
    def test_device(self):
        b=macho(); self.assertEqual(inspect_macho(io.BytesIO(b),len(b))['minimum_os'],'26.0.0')
    def test_wrong_cpu(self):
        b=macho(cpu=0x01000007)
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def test_simulator(self):
        b=macho(platform=7)
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def test_macos(self):
        b=macho(platform=1)
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def test_dylib(self):
        b=macho(kind=6)
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def test_truncated(self):
        b=macho()[:-1]
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def test_bad_command(self):
        b=bytearray(macho());struct.pack_into('<I',b,36,0)
        with self.assertRaises(ValueError): inspect_macho(io.BytesIO(b),len(b))
    def package(self,exe='Game',extra=None):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);p=Path(d.name)/'test.ipa'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('Payload/Game.app/Info.plist',plistlib.dumps({'CFBundleExecutable':exe}))
            z.writestr('Payload/Game.app/Game',macho())
            if extra: z.writestr(extra,b'')
        return p
    def test_ipa(self): self.assertEqual(check_ipa(self.package())['platform'],'iOS device')
    def test_bad_path(self):
        with self.assertRaises(ValueError): check_ipa(self.package(extra='../x'))
    def test_missing(self):
        with self.assertRaises(ValueError): check_ipa(self.package(exe='Missing'))
    def test_invalid_exe(self):
        with self.assertRaises(ValueError): check_ipa(self.package(exe='../Game'))
if __name__=='__main__':unittest.main()
