import tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
from fusioncore.auto_input import detect
from fusioncore import managed_upstream as m
from fusioncore.build import BuildError
from tests.test_nup069 import fixture,TID
from tests.test_build import module

class AutoBuild(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve();self.src=self.root/'own.nup'
    def test_switch2_placeholder(self):
        fixture(self.src);d=detect(self.src);self.assertEqual((d['title'],d['version'],d['versions']),(TID,'v262144',['v262144']))
    def test_switch1(self):
        fixture(self.src,title='0100000000010000',placeholder=False);d=detect(self.src);self.assertEqual(d['title'],'0100000000010000');self.assertEqual(d['versions'],['v262144','v0'])
    def test_explicit_mismatch(self):
        fixture(self.src)
        with self.assertRaisesRegex(BuildError,'differs from detected'):detect(self.src,'0100000000010000')
    def test_romfs_missing(self):
        fixture(self.src,rom=False)
        with self.assertRaisesRegex(BuildError,'RomFS'):detect(self.src)
        self.assertEqual(detect(self.src,game=False)['version'],'v262144')
    def test_folder_nup(self):
        fixture(self.src);self.assertEqual(detect(self.root)['source'],self.src)
    def test_recommended_update(self):
        fixture(self.src,placeholder=False);p=self.root/'dm/games'/TID/'game.tsv';p.parent.mkdir(parents=True);p.write_text('name\tSynthetic\npackage\tv0\nbuild\tv0\tbase\nbuild\tv262144\tupdate\n')
        with patch.object(m,'managed_runtime',return_value=self.root),patch.object(m,'audit',return_value={'blockers':[],'warnings':[]}),patch.object(m,'fork_build',return_value=self.root/'job') as build,patch.object(m.sys,'platform','darwin'):
            m.build(self.root,self.src,'','Auto',self.root/'out',log=lambda _:None);self.assertEqual(build.call_args.args[3],'v0')
    def test_no_profile(self):
        fixture(self.src)
        with patch.object(m,'managed_runtime',return_value=self.root),patch.object(m,'fork_build') as build:
            with self.assertRaisesRegex(BuildError,'Persona 3 Reload'):m.build(self.root,self.src,'','Auto',self.root/'out',log=lambda _:None)
            build.assert_not_called()
    def test_dump(self):
        for v in ('base','updates/262144'):
            ex=self.root/v/'exefs';ex.mkdir(parents=True);(self.root/v/'romfs').mkdir();npdm=bytearray(0x98);npdm[:4]=b'META';struct.pack_into('<II',npdm,0x70,0x80,24);npdm[0x80:0x84]=b'ACI0';struct.pack_into('<Q',npdm,0x90,int(TID,16));(ex/'main.npdm').write_bytes(npdm);(ex/'main').write_bytes(module()[0])
        self.assertEqual(detect(self.root)['version'],'v262144');self.assertEqual(detect(self.root,version='v0')['version'],'v0')
    def test_explicit_missing_version(self):
        fixture(self.src)
        with self.assertRaisesRegex(BuildError,'Available'):detect(self.src,version='v65536')
