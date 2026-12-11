import tempfile, unittest
from pathlib import Path
from fusioncore.autotools import discover,select
from fusioncore.build import BuildError
from fusioncore.toolprobe import run_cmd
from unittest.mock import patch
import subprocess,sys

class AutoTests(unittest.TestCase):
    def fixture(self,root,name):
        p=root/name/'bin';p.mkdir(parents=True)
        (p/'clang.exe').touch();(p/'ld64.lld.exe').touch();return p
    def test_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=self.fixture(p,'a');b=self.fixture(p,'b');calls=[]
            def fake(cc,ld,out,log):
                calls.append((cc,ld));ok=cc.parent==b and ld.parent==b
                return out,{'status':'passed_requested_probes' if ok else 'blocked','compile':'passed','link':'passed' if ok else 'failed'}
            job,r=select([p/'a',p/'b'],p/'out',lambda _:None,fake)
            self.assertEqual(len(calls),2);self.assertEqual(r['selected']['linker'],str(b/'ld64.lld.exe'));self.assertTrue((job/'selection-report.json').is_file())
    def test_all_fail(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.fixture(p,'a')
            _,r=select([p/'a'],p/'out',lambda _:None,lambda *a,**k:(p,{'status':'blocked','compile':'passed','link':'failed'}))
            self.assertIsNone(r['selected']);self.assertEqual(r['status'],'blocked')
    def test_empty(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);_,r=select([p],p/'out',lambda _:None);self.assertEqual(r['attempts'],[])
    def test_missing(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(BuildError):discover([Path(t)/'absent'])
    def test_bounded(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for n in range(9):self.fixture(p,str(n))
            self.assertEqual(len(discover([p])),8)
    def test_timeout(self):
        with patch('fusioncore.toolprobe.subprocess.run',side_effect=subprocess.TimeoutExpired(['compiler'],45)):
            with self.assertRaisesRegex(BuildError,'timed out'):run_cmd([sys.executable],lambda _:None)
