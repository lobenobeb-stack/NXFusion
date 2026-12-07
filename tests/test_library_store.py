import sys, tempfile, unittest, zipfile, plistlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from library_store import Library, inspect_package

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.ipa=self.root/'nxfusion.ipa'; self.info={'CFBundleDisplayName':'Test game','CFBundleIdentifier':'org.nxnative.0100183010f12000','CFBundleShortVersionString':'1.08'}
        with zipfile.ZipFile(self.ipa,'w') as z:z.writestr('Payload/Game.app/Info.plist',plistlib.dumps(self.info))
        self.lib=Library(self.root/'settings')
    def test_import(self):
        a=self.lib.add(self.ipa);self.assertEqual(a['title_id'],'0100183010F12000');self.assertFalse(a['verified']);self.assertEqual(Library(self.lib.root).items,[a])
    def test_duplicate_and_cover(self):
        a=self.lib.add(self.ipa);a['cover']='local.png';self.lib.save();self.lib.add(self.ipa);self.assertEqual(len(self.lib.items),1);self.assertEqual(self.lib.items[0]['cover'],'local.png')
    def test_verified(self):
        a=self.lib.add(self.ipa,True,{'engine':'nxfusion','target_chip_requested':'a20'});self.assertTrue(a['verified']);self.assertEqual(a['chip'],'a20')
    def test_remove_not_delete(self):
        a=self.lib.add(self.ipa);self.lib.remove(a['path']);self.assertTrue(self.ipa.exists());self.assertEqual(self.lib.items,[])
    def test_search(self):
        self.lib.add(self.ipa);self.assertEqual(len(self.lib.search('TEST')),1);self.assertEqual(len(self.lib.search('010018')),1);self.assertEqual(self.lib.search('other'),[])
    def test_settings(self):
        self.lib.settings={'repo':'owner/private'};self.lib.save();self.assertEqual(Library(self.lib.root).settings,self.lib.settings)
    def test_mac_app(self):
        p=self.root/'Game.app';(p/'Contents').mkdir(parents=True);(p/'Contents/Info.plist').write_bytes(plistlib.dumps(self.info));self.assertEqual(inspect_package(p)['kind'],'app')
    def test_ambiguous_metadata(self):
        with zipfile.ZipFile(self.ipa,'a') as z:z.writestr('Payload/Other.app/Info.plist',plistlib.dumps(self.info))
        with self.assertRaises(ValueError):self.lib.add(self.ipa)
if __name__=='__main__':unittest.main()
