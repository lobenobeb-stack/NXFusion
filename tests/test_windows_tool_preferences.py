import tempfile, unittest, json
from pathlib import Path
from fusioncore.windows_tool_preferences import reuse,remember,read_config,shared_file
from fusioncore.build import BuildError
from fusioncore.tool_setup import verify_folder

class ToolPreferences(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.slot=self.base/'upstream-runtimes'/'fusion-new'
        self.slot.mkdir(parents=True)
        self.sdk=self.base/'iPhoneOS26.sdk';self.sdk.mkdir()
        (self.sdk/'SDKSettings.json').write_text('{}')
        self.metal=self.base/'metal';self.metal.mkdir()
        for name in ('metal.exe','metallib.exe'):(self.metal/name).touch()
    def put(self,slot,values):
        p=self.base/'upstream-runtimes'/slot
        p.mkdir(exist_ok=True)
        (p/'toolchain.json').write_text(json.dumps(values))
    def test_shared_reuse_and_explicit_precedence(self):
        remember(self.base,{'ios_sdk':str(self.sdk),'metal_dir':str(self.metal)},verify_folder)
        self.put('fusion-new',{'ios_sdk':'explicit-choice','other':'preserve'})
        got=reuse(self.base,self.slot,verify_folder)
        self.assertEqual(got,{'ios_sdk':'explicit-choice','metal_dir':str(self.metal.resolve()),'other':'preserve'})
        self.assertEqual(read_config(self.slot/'toolchain.json'),got)
    def test_unique_prior_paths(self):
        self.put('fusion-old',{'ios_sdk':str(self.sdk)})
        self.put('fusion-older',{'metal_dir':str(self.metal),'ios_sdk':str(self.sdk)})
        got=reuse(self.base,self.slot,verify_folder)
        self.assertEqual(got,{'ios_sdk':str(self.sdk.resolve()),'metal_dir':str(self.metal.resolve())})
    def test_ambiguous_prior_paths(self):
        other=self.base/'Other.sdk';other.mkdir();(other/'SDKSettings.json').write_text('{}')
        self.put('fusion-a',{'ios_sdk':str(self.sdk)})
        self.put('fusion-b',{'ios_sdk':str(other)})
        self.assertEqual(reuse(self.base,self.slot,verify_folder,lambda _:None),{})
        self.assertFalse((self.slot/'toolchain.json').exists())
    def test_missing_and_corrupt_preferences(self):
        shared_file(self.base).write_text('not json')
        self.put('fusion-old',{'ios_sdk':str(self.sdk),'metal_dir':'missing'})
        self.assertEqual(reuse(self.base,self.slot,verify_folder,lambda _:None),{'ios_sdk':str(self.sdk.resolve())})
        self.assertEqual(shared_file(self.base).read_text(),'not json')
    def test_invalid_explicit_config_not_overwritten(self):
        p=self.slot/'toolchain.json';p.write_text('bad')
        with self.assertRaises(BuildError):reuse(self.base,self.slot,verify_folder)
        self.assertEqual(p.read_text(),'bad')
    def test_reject_invalid_saved_tool(self):
        with self.assertRaises(BuildError):remember(self.base,{'metal_dir':'missing'},verify_folder)
        self.assertFalse(shared_file(self.base).exists())
