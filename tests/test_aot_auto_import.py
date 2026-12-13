import struct, tempfile, unittest, shutil, os
from pathlib import Path
from ci.aot_device_candidate import fixture_inputs, replace_text, MAIN, PROVIDER, host_test
from tests.test_aot_dynamic_next import fixture
from fusioncore.aot_dynamic_next import translate_dynamic_auto
from fusioncore.a64 import TranslationError

class AutoImport(unittest.TestCase):
    def test_import_guard_and_metadata(self):
        for fast in (False,True):
            src=translate_dynamic_auto(fixture_inputs(),fast_dispatch=fast)
            self.assertIn('if(pc!=16392)return 3;',src)
            self.assertNotIn('case 4100:',src)
            self.assertNotIn('case 16388:',src)
    def test_execution(self):
        if os.name=='nt' or not (shutil.which('clang++') or shutil.which('g++')):
            self.skipTest('Unix C++ compiler needed')
        for fast in (False,True):
            with tempfile.TemporaryDirectory() as tmp:
                host_test(translate_dynamic_auto(fixture_inputs(),fast_dispatch=fast),Path(tmp))
    def test_unresolved_and_unrecognized(self):
        with self.assertRaises(TranslationError):translate_dynamic_auto(fixture_inputs()[:1])
        for word in (0xd63f0040,0xf9400421,0xf9400022):
            main=list(MAIN)
            main[5 if word==0xd63f0040 else 4]=word
            with self.assertRaises(TranslationError):
                translate_dynamic_auto([('main',replace_text(fixture(),main)),('sdk',replace_text(fixture(True),PROVIDER))])
    def test_mutated_slot_fails_guard(self):
        # Explicitly write zero into the relocated slot before loading it.
        main=(0x14000002,4096,0xaa1e03e2,0xd0000001,0xf900003f,
              0xd0000001,0xf9400021,0xd63f0020,0xaa0203fe,0xd65f03c0)
        src=translate_dynamic_auto([('main',replace_text(fixture(),main)),('sdk',replace_text(fixture(True),PROVIDER))])
        self.assertIn('if(pc!=16392)return 3;',src)
        if os.name=='nt' or not (cc:=shutil.which('clang++') or shutil.which('g++')):
            self.skipTest('Unix C++ compiler needed')
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);cpp=p/'test.cpp';exe=p/'test'
            cpp.write_text(src+'\nint main(){uint64_t out=1234;return fusion_run(35,100,&out)==3&&out==1234?0:1;}\n')
            subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(cpp),'-o',str(exe)],check=True,capture_output=True,timeout=60)
            subprocess.run([str(exe)],check=True,timeout=5)
