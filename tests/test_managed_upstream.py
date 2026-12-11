import tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from fusioncore import managed_upstream as m
from fusioncore.build import BuildError
from tests.test_nup069 import fixture,TID

class ManagedTests(unittest.TestCase):
    def test_platforms(self):
        self.assertEqual(m.backend('win32','AMD64')[0],m.windows_build.PIN)
        self.assertEqual(m.backend('darwin','arm64')[0],m.engine.PIN)
        with self.assertRaises(BuildError):m.backend('linux','x86_64')
    def test_setup_and_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            setup=Mock(side_effect=lambda path,**kw:path.mkdir(parents=True));status=Mock(return_value={'head':'pin','dirty':False})
            with patch.object(m,'backend',return_value=('pin',setup,status)):
                a=m.managed_runtime(d,lambda x:None);b=m.managed_runtime(d,lambda x:None)
                self.assertEqual(a,b);setup.assert_called_once();self.assertEqual(status.call_count,2)
                status.return_value['dirty']=True
                with self.assertRaises(BuildError):m.managed_runtime(d)
    def test_registered_versions(self):
        with tempfile.TemporaryDirectory() as d:
            title='0400000000000000';p=Path(d)/'dm/games'/title/'game.tsv';p.parent.mkdir(parents=True);p.write_text('name\tSynthetic\nbuild\tv65536\t1.1.0\tmain='+'ab'*16+'\n')
            self.assertEqual(m.registered_version(d,title,'v65536')['name'],'Synthetic')
            with self.assertRaisesRegex(BuildError,'v65536'):m.registered_version(d,title,'v0')
            with self.assertRaisesRegex(BuildError,'no registered'):m.registered_version(d,'0100000000000000','v0')
    def test_route_windows_and_mac(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'game.nup';fixture(source,placeholder=False);profile={'name':'Synthetic','builds':{'v0':{'display':'1.0'}}}
            with patch.object(m,'managed_runtime',return_value=root),patch.object(m,'registered_version',return_value=profile),patch.object(m,'audit',return_value={'blockers':[],'warnings':[]}),patch.object(m.windows_build,'build',return_value=root/'output') as w,patch.object(m,'fork_build',return_value=root/'output') as mac:
                for os_name in ('win32','darwin'):
                    with patch.object(m.sys,'platform',os_name):self.assertEqual(m.build(root,source,TID,'v0',root/'out'),root/'output')
                w.assert_called_once();self.assertFalse(w.call_args.kwargs['experimental']);mac.assert_called_once()
    def test_bad_inputs_do_not_download(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'managed_runtime') as rt:
            p=Path(d)/'game.xci';p.write_bytes(b'fake')
            with self.assertRaises(BuildError):m.build(d,p,'0100000000000000','v0',d)
            rt.assert_not_called()
    def test_audit_failure_stops_compiler(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'game.nup';fixture(p,placeholder=False)
            with patch.object(m,'managed_runtime',return_value=Path(d)),patch.object(m,'registered_version'),patch.object(m,'audit',return_value={'blockers':['wrong version'],'warnings':[]}),patch.object(m.windows_build,'build') as w:
                with self.assertRaisesRegex(BuildError,'wrong version'):m.build(d,p,TID,'v0',Path(d)/'out')
                w.assert_not_called()
if __name__=='__main__':unittest.main()
