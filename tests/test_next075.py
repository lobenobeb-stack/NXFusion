import tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
from fusioncore import next_windows as n
from fusioncore.build import BuildError
class NextTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.title='010015100B514000'
  p=self.root/'dm/games'/self.title;p.mkdir(parents=True);(p/'game.tsv').write_text('name\tExample\nbuild\tv0\t1.0\nbuild\tv65536\t1.1\npackage\tv0\n')
 def test_slot(self):
  slot,adapter,python=n.locations(self.root);self.assertIn(n.PIN[:12],str(slot));self.assertEqual(adapter.parent,slot)
 def test_env(self):
  with patch.dict(os.environ,{'DM_GAME':'wrong','XLATE':'wrong','NSPB_REPO':'wrong','DM_ALLOW_OTHER_METAL':'1','PYTHONPATH':'wrong'}):
   slot,adapter,python=n.locations(self.root);env=n.environment(slot,adapter,python)
  self.assertEqual(env['NSPB_REPO'],str(adapter/'engine'));self.assertEqual(env['DM_REWRITE_J'],'1');self.assertTrue(all(x not in env for x in ('DM_GAME','XLATE','DM_ALLOW_OTHER_METAL','PYTHONPATH')))
 def test_probes(self):
  rows=[dict(id=x,state='ok',required=True) for x in ('probe_compile','probe_link','probe_metal')];n.validate_probes(rows,0)
  for r,rc in ((rows[:-1],0),(rows,1),(rows+rows,0),([],0)):
   with self.assertRaises(BuildError):n.validate_probes(r,rc)
 def test_device(self):
  for chip in ('a13','a15'):
   with self.assertRaises(BuildError):n.device_policy(self.root,self.title,chip)
  p=self.root/'dm/gfx/nvn';p.mkdir(parents=True);(p/'nvn_mtl.m').write_text('supportsBCTextureCompression DM_NO_BC_ASTC')
  for chip in ('a14','a15','a16'):self.assertTrue(n.device_policy(self.root,self.title,chip)['legacy_beta'])
  with self.assertRaises(BuildError):n.device_policy(self.root,'040091C0232EE000','a16')
 def test_catalog(self):
  p=n.catalog(self.root);self.assertEqual(len(p),1);self.assertEqual(p[0]['versions'],['v0','v65536']);self.assertFalse(p[0]['gameplay_verified'])
 def test_version(self):
  with patch.object(n,'detect',return_value={'title':self.title,'versions':['v65536','v0']}):self.assertEqual(n.choose_version(self.root,'unused')[2],'v0')
  with patch.object(n,'detect',return_value={'title':self.title,'versions':['v999']}):
   with self.assertRaises(BuildError):n.choose_version(self.root,'unused')
 def test_wrapper(self):compile(n.DRIVER,'driver','exec')
 def test_invalid_config(self):
  for k in ('ios_sdk','metal_dir','bad'):
   with self.assertRaises(BuildError):n.configure(self.root,k,self.root)
