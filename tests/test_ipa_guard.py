import tempfile, unittest, struct, zipfile, plistlib, stat
from pathlib import Path
from fusioncore.build import validate_ipa, BuildError

class IPA(unittest.TestCase):
    def fixture(self,p,platforms=(2,),entry=True,symlink=False,extra_executable=b''):
        commands=[struct.pack('<6I',0x32,24,n,0,0,0) for n in platforms]
        if entry:commands.append(struct.pack('<IIQQ',0x80000028,24,0,0))
        raw=b''.join(commands)
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('Payload/A.app/Info.plist',plistlib.dumps({'CFBundleExecutable':'A'}))
            z.writestr('Payload/A.app/A',struct.pack('<8I',0xfeedfacf,0x100000c,0,2,len(commands),len(raw),0,0)+raw+extra_executable)
            if symlink:
                info=zipfile.ZipInfo('Payload/A.app/link');info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(info,'other')
    def test_conflicting(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.ipa';self.fixture(p,(2,7))
            with self.assertRaises(BuildError):validate_ipa(p)
    def test_no_entry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.ipa';self.fixture(p,entry=False)
            with self.assertRaises(BuildError):validate_ipa(p)
    def test_link(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.ipa';self.fixture(p,symlink=True)
            with self.assertRaises(BuildError):validate_ipa(p)

    def test_verified_report(self):
        import json
        from fusioncore.build import verify_build_artifact
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.ipa';self.fixture(p);r=Path(d)/'report.json'
            r.write_text(json.dumps({'status':'ipa_structurally_valid','ipa':validate_ipa(p)}))
            verified=verify_build_artifact(p,r);self.assertTrue(verified['archive_integrity_verified']);self.assertFalse(verified['playable_verified']);self.assertEqual(verified['zip_members_verified'],2)
            with zipfile.ZipFile(p,'a') as z:z.writestr('Payload/A.app/data',b'new')
            with self.assertRaisesRegex(BuildError,'does not match'):verify_build_artifact(p,r)
    def test_corrupted_payload_with_current_hash_rejected(self):
        import json
        from fusioncore.build import verify_build_artifact
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.ipa';self.fixture(p)
            with zipfile.ZipFile(p,'a') as z:z.writestr('Payload/A.app/data',b'abcde_unique_payload')
            p.write_bytes(p.read_bytes().replace(b'abcde_unique_payload',b'zbcde_unique_payload'))
            r=Path(d)/'report.json';r.write_text(json.dumps({'status':'ipa_structurally_valid','ipa':validate_ipa(p)}))
            with self.assertRaisesRegex(BuildError,'CRC'):verify_build_artifact(p,r)
