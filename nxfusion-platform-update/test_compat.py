import hashlib, tempfile, unittest
from pathlib import Path
import compat as c

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.addCleanup(self.tmp.cleanup)
    def nso(self,name='main',byte=17):
        h=bytearray(256);h[:4]=b'NSO0';h[0x40:0x60]=bytes([byte])*32
        data=bytes(h)+b'fixture';(self.p/name).write_bytes(data);return data
    def profile(self,version='v0',main='11'*16,extra=''):
        path=self.p/'game.tsv';path.write_text(f'program_id\t{c.TITLE}\nbuild\t{version}\t1.0\tmain={main}{extra}\n');return path
    def test_hash(self):
        data=self.nso();m=c.modules(self.p)['main'];self.assertEqual(m['build_id'],'11'*32);self.assertEqual(m['sha256'],hashlib.sha256(data).hexdigest())
    def test_truncated(self):
        (self.p/'main').write_bytes(b'NSO0');self.assertRaises(ValueError,c.modules,self.p)
    def test_zero(self):
        self.nso(byte=0);self.assertRaises(ValueError,c.modules,self.p)
    def test_missing(self):
        self.assertRaises(ValueError,c.modules,self.p)
    def test_exact(self):
        self.nso();p=self.profile();r=c.inspect(self.p,c.TITLE,'v0',0,p);self.assertEqual(r['profile_status'],'exact_recorded_module_match');self.assertFalse(r['gameplay_verified'])
    def test_version(self):
        self.nso();p=self.profile();self.assertEqual(c.check_profile(p,'v65536',c.modules(self.p)),'unregistered_version')
    def test_mismatch(self):
        self.nso();p=self.profile(main='22'*16);self.assertEqual(c.check_profile(p,'v0',c.modules(self.p)),'module_mismatch_or_incomplete_evidence')
    def test_incomplete(self):
        self.nso();self.nso('sdk',22);p=self.profile();self.assertEqual(c.check_profile(p,'v0',c.modules(self.p)),'module_mismatch_or_incomplete_evidence')
    def test_wrong_title(self):
        self.nso();p=self.profile();self.assertEqual(c.check_profile(p,'v0',c.modules(self.p),'01006E001823C000'),'profile_program_identity_unconfirmed')
    def test_missing_profile(self):
        self.nso();self.assertEqual(c.inspect(self.p,c.TITLE,'v0',0)['profile_status'],'missing_profile')
    def test_diagnostics(self):
        r=c.diagnose(['provisional game profile: guess','shader compilation failed','ASTC unsupported','jetsam','CRASH sig=4']);self.assertEqual(sum(r['signal_counts'].values()),5);self.assertFalse(r['root_cause_confirmed'])
    def test_no_overwrite(self):
        p=self.p/'env.txt';c.save_new(p,'old');self.assertRaises(FileExistsError,c.save_new,p,'new');self.assertEqual(p.read_text(),'old')
    def test_identity(self):
        self.assertRaises(ValueError,c.identity,c.TITLE,'auto',0);self.assertRaises(ValueError,c.identity,c.TITLE,'v0',-1)
    def test_presets(self):
        self.assertIn('DM_NO_BC_ASTC=all',c.LEGACY_ENV);self.assertNotIn('DM_TEST_NO_BC',c.LEGACY_ENV);self.assertFalse(c.LEGACY & c.MODERN)
