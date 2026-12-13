import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore.package_identity import validate_identity,package_folder,identify
from fusioncore.build import BuildError
from fusioncore.build_queue import BuildQueue
from fusioncore.phone_export import export

T='0100000000000000'
class AutomationTests(unittest.TestCase):
    def test_metadata_and_override(self):
        self.assertEqual(validate_identity({'title':T,'versions':['v0','v65536']})['version'],'v65536')
        self.assertEqual(validate_identity({'title':T,'versions':['v0','v65536']},T,'v0')['versions'],['v0'])
        for record,title,version in [
            ({'title':T,'versions':['v0','v0']},'','auto'),
            ({'title':T,'versions':['v0']},'0100000000001000','auto'),
            ({'title':T,'versions':['v0']},'','v65536'),
            ({'title':T,'versions':['v4294967296']},'','auto')]:
            with self.assertRaises(BuildError):validate_identity(record,title,version)
    def test_source_scope_and_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);source=p/'Game';source.mkdir();game=source/'wrong-name.nsp';game.touch()
            key=p/'local.keys';key.touch()
            self.assertEqual(package_folder(game),source.resolve())
            (source/'update.nsp').touch()
            with self.assertRaises(BuildError):package_folder(game)
            def run(cmd,**kw):
                self.assertEqual(kw['stdout'],-3)
                Path(cmd[-1]).write_text(json.dumps({'title':T,'versions':['v0','v65536']}))
                return type('Result',(),{'returncode':0})()
            with patch('fusioncore.package_identity.subprocess.run',side_effect=run):
                self.assertEqual(identify(p,'python',{},source,key)['title'],T)
    def test_retry(self):
        q=BuildQueue();q.add('A',lambda:None);q.add('B',lambda:None)
        q.take();q.finish(False)
        self.assertTrue(q.retry_failed());self.assertEqual(q.take().label,'A')
        q.finish(True);self.assertEqual(q.take().label,'B')
    def test_export_refuses_unmatched_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);ipa=p/'game.ipa';ipa.write_bytes(b'not a game')
            with patch('fusioncore.phone_export.verify_build_artifact',side_effect=BuildError('mismatch')):
                with self.assertRaises(BuildError):export(ipa,p)
            self.assertEqual(list(p.iterdir()),[ipa])
