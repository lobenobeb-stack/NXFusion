import tempfile, unittest, struct
from pathlib import Path
from fusioncore import next_windows as n
from fusioncore.game_compat import audit
from fusioncore.build import BuildError

class ProfileFix(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name);self.title='040091C0232EE000';self.version='v262144';self.bid='ab'*16
        self.source=self.root/'game'
        for p in (self.source/'base',self.source/'updates/262144'):
            (p/'romfs').mkdir(parents=True);self.modules(p/'exefs')
        self.cache=self.root/'cache'
    def modules(self,p):
        p.mkdir(parents=True);h=bytearray(0x98);h[:4]=b'META';struct.pack_into('<II',h,0x70,0x80,24);h[0x80:0x84]=b'ACI0';struct.pack_into('<Q',h,0x90,int(self.title,16));(p/'main.npdm').write_bytes(h)
        h=bytearray(256);h[:4]=b'NSO0';h[0x40:0x50]=bytes.fromhex(self.bid);(p/'main').write_bytes(h)
    def registered(self,root,version):
        p=root/'dm/games'/self.title/'game.tsv';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(f'name\tExample\nbuild\t{version}\t1.0\tmain={self.bid}\npackage\t{version}\n')
    def test_missing(self):
        with self.assertRaisesRegex(BuildError,self.title):n.choose_version(self.root,self.source)
    def test_approved(self):
        d,p,v=n.choose_version(self.root,self.source,allow_experimental=True,chip='a18');self.assertIsNone(p);self.assertEqual(v,self.version);self.assertEqual(d['title'],self.title)
    def test_older_rejected(self):
        for chip in ['a13','a14','a15','a16']:
            with self.assertRaisesRegex(BuildError,'Older-device'):n.choose_version(self.root,self.source,allow_experimental=True,chip=chip)
    def test_audit_guards(self):
        self.assertTrue(audit(self.root,self.source,self.title,self.version)['blockers']);self.assertFalse(audit(self.root,self.source,self.title,self.version,allow_provisional=True)['blockers'])
        (self.source/'updates/262144/romfs').rmdir();self.assertTrue(audit(self.root,self.source,self.title,self.version,allow_provisional=True)['blockers'])
    def test_registered_mismatch(self):
        self.registered(self.root,self.version);p=self.source/'updates/262144/exefs/main';b=bytearray(p.read_bytes());b[0x40]=1;p.write_bytes(b)
        self.assertTrue(audit(self.root,self.source,self.title,self.version,allow_provisional=True)['blockers'])
    def test_derived_version(self):
        self.registered(self.root,'v0');self.assertEqual(n.choose_version(self.root,self.source)[2],'v0')
        self.assertEqual(n.choose_version(self.root,self.source,version=self.version,allow_experimental=True)[2],self.version)
    def test_generated_identity(self):
        exefs=self.cache/'extract'/self.version/'ExeFS';self.modules(exefs)
        with self.assertRaises(BuildError):n.verify_built_modules(self.root,self.cache,self.title,self.version,None,True)
        self.registered(self.cache/'generated-profile-root',self.version)
        self.assertEqual(n.verify_built_modules(self.root,self.cache,self.title,self.version,None,True)[0]['status'],'match')
        b=bytearray((exefs/'main').read_bytes());b[0x40]=1;(exefs/'main').write_bytes(b)
        with self.assertRaises(BuildError):n.verify_built_modules(self.root,self.cache,self.title,self.version,None,True)
    def test_unknown_title_mismatch(self):
        with self.assertRaises(BuildError):n.choose_version(self.root,self.source,title='010015100B514000',allow_experimental=True)
