import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from PIL import Image
from studio import load_state,save_state,asset_copy,DEFAULT,art_image
class LibraryTests(unittest.TestCase):
    def test_preferences(self):
        with TemporaryDirectory() as t:
            p=Path(t)/'library.json'; s={**DEFAULT,'theme':'Ocean','accent':'#112233','dim':27,'games':[{'id':'1','name':'Test','module':'main','title_id':'','version':'v0'}]};save_state(p,s);self.assertEqual(load_state(p),s)
    def test_invalid_preferences(self):
        with TemporaryDirectory() as t:
            p=Path(t)/'library.json';p.write_text('{"theme":"bad","accent":"bad","blur":99,"games":null}');s=load_state(p);self.assertEqual((s['theme'],s['accent'],s['blur'],s['games']),('Midnight','',30,[]))
    def test_local_art(self):
        with TemporaryDirectory() as t:
            p=Path(t);a=p/'art.png';Image.new('RGB',(320,200),'red').save(a);b=asset_copy(a,p);a.unlink();self.assertEqual(art_image(b,'Test',(132,164),'#112233','#222222').size,(132,164))
    def test_theme_backgrounds(self):
        from studio import theme_art,THEMES
        import hashlib
        hashes=set()
        for name in THEMES:
            im=theme_art(name,(640,180));self.assertEqual(im.size,(640,180));hashes.add(hashlib.sha256(im.tobytes()).hexdigest())
        self.assertEqual(len(hashes),len(THEMES))
