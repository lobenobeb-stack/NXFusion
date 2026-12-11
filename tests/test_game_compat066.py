import hashlib,struct,tempfile,unittest
from pathlib import Path
from fusioncore.game_compat import audit, nup_versions, SUPER,TOC,PKG
from fusioncore.build import BuildError

class GameCompat(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.source=self.root/'game';self.source.mkdir();self.tid='040091C0232EE000';self.ver='v262144';self.bid='ab'*16
        p=self.root/'dm/games'/self.tid/'game.tsv';p.parent.mkdir(parents=True);p.write_text(f'name\tExample\nbuild\t{self.ver}\t1.2\tmain={self.bid}\t sdk={"cd"*16}\npackage\t{self.ver}\nshader_versions\tv0 {self.ver}\n')
        self.dump(self.source/'base');self.dump(self.source/'updates/262144')
    def dump(self,p,tid=None):
        e=p/'exefs';e.mkdir(parents=True);(p/'romfs').mkdir();h=bytearray(0x98);h[:4]=b'META';struct.pack_into('<II',h,0x70,0x80,24);h[0x80:0x84]=b'ACI0';struct.pack_into('<Q',h,0x90,int(tid or self.tid,16));(e/'main.npdm').write_bytes(h)
        for name,bid in [('main',self.bid),('sdk','cd'*16)]:
            h=bytearray(256);h[:4]=b'NSO0';h[0x40:0x50]=bytes.fromhex(bid);(e/name).write_bytes(h)
    def check(self,version=None,title=None):return audit(self.root,self.source,title or self.tid,version or self.ver)
    def test_matching_dump(self):
        d=self.check();self.assertEqual(d['status'],'registered_dump_modules_match');self.assertFalse(d['playable_verified']);self.assertEqual(d['profile']['recommended'],self.ver);self.assertEqual(len(d['module_checks']),2)
    def test_bad_module(self):
        p=self.source/'updates/262144/exefs/main';h=bytearray(p.read_bytes());h[0x40]=1;p.write_bytes(h);self.assertEqual(self.check()['status'],'blocked')
    def test_missing_module(self):
        (self.source/'updates/262144/exefs/sdk').unlink();self.assertEqual(self.check()['status'],'blocked')
    def test_wrong_title(self):self.assertEqual(self.check(title='0100000000001000')['status'],'blocked')
    def test_missing_update(self):self.assertEqual(self.check(version='v65536')['status'],'blocked')
    def test_missing_romfs(self):
        (self.source/'updates/262144/romfs').rmdir();self.assertEqual(self.check()['status'],'blocked')
    def test_unknown_dump(self):
        (self.root/'dm/games'/self.tid/'game.tsv').unlink();self.assertIn('installed profile',str(self.check()['blockers']))
    def test_nup_folder_unknown(self):
        p=self.root/'other';p.mkdir();(p/'example.nup').write_bytes(b'NUP');r=audit(self.root,p,'0100000000001000','v0');self.assertIn('installed profile',str(r['blockers']))
    def test_invalid_id(self):
        with self.assertRaises(BuildError):self.check(title='../invalid')
    def test_invalid_npdm(self):
        p=self.source/'base/exefs/main.npdm';p.write_bytes(b'META');self.assertEqual(self.check()['status'],'blocked')
    def nup(self):
        p=self.root/'game.nup';records=PKG.pack(int(self.tid,16),0,0,0,0,0,0,0,0,0,0)+PKG.pack(int(self.tid,16)+0x800,0,0,0,262144,1,0,0,0,0,0)
        size=TOC.size+len(records)+24;toc=TOC.pack(b'TOC\x01',2,1,0,size,0,0)+records+b'\0'*24;blob=(SUPER.size+len(toc)+15)//16*16;head=SUPER.pack(b'NUP\x01',SUPER.size,0,SUPER.size,len(toc),hashlib.sha256(toc).digest(),blob,blob,2,0,b'\0'*16,b'\0'*32);p.write_bytes(head+toc+b'\0'*(blob-len(head)-len(toc)));return p
    def test_nup_metadata(self):
        p=self.nup();self.assertEqual(nup_versions(p),['v0',self.ver]);r=audit(self.root,p,self.tid,'v65536');self.assertEqual(r['status'],'blocked');self.assertFalse(r['playable_verified'])
    def test_nup_checksum(self):
        p=self.nup();raw=bytearray(p.read_bytes());raw[SUPER.size+1]^=1;p.write_bytes(raw)
        with self.assertRaisesRegex(BuildError,'checksum'):nup_versions(p)
