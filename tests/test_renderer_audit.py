import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore import renderer_audit as a

class RendererAudit(unittest.TestCase):
    def test_git_blob(self):
        self.assertEqual(a.blob_id(b'hello\n'),'ce013625030ba8dba906f756967f9e9ca394464a')
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            r=a.audit(d);self.assertEqual(r['status'],'source_unverified');self.assertFalse(r['gpu_astc_verified']);self.assertFalse(r['source_features']['nvn_upload_call_sites'])
    def test_fixture_exact_and_modified(self):
        with tempfile.TemporaryDirectory() as d,patch.object(a,'BLOBS',{'a.c':a.blob_id(b'hello\n')}):
            p=Path(d)/'a.c';p.write_bytes(b'hello\n');r=a.audit(d)
            self.assertEqual(r['status'],'reviewed_source_present');self.assertTrue(r['source_features']['native_bc_path']);self.assertFalse(r['older_iphone_gameplay_verified'])
            p.write_bytes(b'hello\r\n');r=a.audit(d);self.assertEqual(r['files'][0]['status'],'changed');self.assertFalse(r['source_features']['native_bc_path'])
    def test_no_symlink_escape(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as other,patch.object(a,'BLOBS',{'a.c':a.blob_id(b'x')}):
            p=Path(other)/'file';p.write_bytes(b'x')
            try:(Path(d)/'a.c').symlink_to(p)
            except OSError:self.skipTest('symlink not allowed')
            self.assertEqual(a.audit(d)['status'],'source_unverified')
