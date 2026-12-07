import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from appearance import THEMES,DEFAULT,normalize,stylesheet,background_path
from library_store import Library

class AppearanceTests(unittest.TestCase):
    def test_defaults(self):self.assertEqual(normalize(None),DEFAULT)
    def test_presets(self):
        self.assertEqual(len(THEMES),6)
        for name in THEMES:
            p=normalize({'theme':name});self.assertEqual(p['theme'],name);self.assertIn(THEMES[name][4],stylesheet(p))
    def test_invalid_theme(self):self.assertEqual(normalize({'theme':'bad'}),DEFAULT)
    def test_clamp(self):self.assertEqual(normalize({'blur':100,'brightness':-4,'transparency':99}),dict(DEFAULT,blur=30,brightness=0,transparency=30))
    def test_bad_types(self):self.assertEqual(normalize({'blur':True,'brightness':'bad','background':'false','theme':[]}),DEFAULT)
    def test_fresh_default(self):
        p=normalize(None);p['theme']='Ocean Blue';self.assertEqual(normalize(None),DEFAULT)
    def test_glass(self):
        self.assertNotEqual(stylesheet(dict(DEFAULT,transparency=0)),stylesheet(dict(DEFAULT,transparency=30)))
    def test_persist(self):
        with tempfile.TemporaryDirectory() as temp:
            l=Library(temp);l.settings['appearance']=normalize({'theme':'Ocean Blue','background':True});l.settings['repo']='owner/private';l.save();loaded=Library(temp);self.assertEqual(loaded.settings,l.settings)
    def test_wallpaper_path(self):self.assertEqual(background_path('/tmp/example').parts[-2:],('appearance','background.png'))
if __name__=='__main__':unittest.main()
