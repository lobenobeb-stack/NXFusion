import unittest, tempfile, plistlib, zipfile
from pathlib import Path
from io import BytesIO
from PIL import Image
from fusioncore.artwork import inspect_art,store_icon
from console_library import filtered_games,visible_start,cinematic_backdrop,rounded_cover

def art(c='red'):
    b=BytesIO();Image.new('RGB',(32,32),c).save(b,'PNG');return b.getvalue()
class ArtTests(unittest.TestCase):
    def test_dump(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=p/'extract/v262144';v.mkdir(parents=True);(v/'icon.jpg').write_bytes(art());a=inspect_art(p);self.assertTrue(a['icon']);self.assertEqual(a['kind'],'source');self.assertEqual(store_icon(a['icon'],p),store_icon(a['icon'],p))
    def test_exefs(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'ExeFS').mkdir();(p/'ExeFS/main').touch();(p/'icon.jpg').write_bytes(art());self.assertTrue(inspect_art(p/'ExeFS/main')['icon'])
    def test_ipa(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'Game.ipa';info={'CFBundleDisplayName':'Test Game','CFBundleIcons':{'CFBundlePrimaryIcon':{'CFBundleIconFiles':['CustomIcon']}}}
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('Payload/Game.app/Info.plist',plistlib.dumps(info));z.writestr('Payload/Game.app/CustomIcon@3x.png',art('blue'));z.writestr('Payload/Game.app/AppIcon.png',art());z.writestr('../escape.png',art())
            result=inspect_art(p);self.assertEqual(result['name'],'Test Game');self.assertEqual(result['kind'],'ipa');self.assertGreater(Image.open(BytesIO(result['icon'])).getpixel((0,0))[2],240);self.assertFalse((p.parent/'escape.png').exists())
    def test_app(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'Test.app';r=p/'Contents/Resources';r.mkdir(parents=True);(p/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleName':'App test','CFBundleIconFile':'GameIcon.png'}));(r/'GameIcon.png').write_bytes(art());self.assertEqual(inspect_art(p)['name'],'App test');self.assertTrue(inspect_art(p)['icon'])
    def test_bad(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'icon.jpg').write_bytes(b'bad');self.assertIsNone(inspect_art(p)['icon']);z=p/'bad.ipa';z.write_bytes(b'bad');self.assertIsNone(inspect_art(z)['icon'])
    def test_carousel(self):
        g=[{'id':'1','name':'Alpha'},{'id':'2','name':'Beta'}];self.assertEqual(filtered_games(g,['2'])[0]['id'],'2');self.assertEqual(filtered_games(g,[],'beta')[0]['id'],'2');self.assertEqual(visible_start(15,10,5,0),6);self.assertEqual(visible_start(2,1,5,12),0)
    def test_art_effects(self):
        im=Image.new('RGB',(200,100),'white');out=cinematic_backdrop(im,(800,400));self.assertEqual(out.size,(800,400));self.assertLess(out.getpixel((0,399))[0],out.getpixel((500,180))[0]);self.assertEqual(rounded_cover(im,(100,100)).getpixel((0,0))[3],0)

    def test_export_build_icon(self):
        from fusioncore.artwork import export_build_icon
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=p/'work/extract/v1';v.mkdir(parents=True);(v/'icon.jpg').write_bytes(art());job=p/'job';job.mkdir();self.assertFalse(export_build_icon(job,p/'work','v2'));self.assertTrue(export_build_icon(job,p/'work','v1'));self.assertTrue((job/'library-icon.jpg').is_file())
