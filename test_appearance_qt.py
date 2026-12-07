"""Desktop CI exercises real Qt wallpaper import, theme controls and persistence."""
import os,sys,tempfile,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QImage,QColor
except ImportError:
    if __name__=="__main__": raise
    raise unittest.SkipTest("PySide6 unavailable; run desktop CI for Qt tests")
from appearance import THEMES,DEFAULT,background_path
from appearance_qt import import_background,read_image
from studio import Studio
from library_store import Library

class AppearanceQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.window=Studio(Library(self.root/'lib'));self.addCleanup(self.window.close)
    def fixture(self):
        p=self.root/'sample.png';image=QImage(100,80,QImage.Format_RGB32);image.fill(QColor('#178caa'));self.assertTrue(image.save(str(p)));return p
    def test_theme_navigation(self):
        self.window.show();self.window.show_page('Appearance')
        for name in THEMES:
            self.window.theme_buttons[name].click();self.app.processEvents();self.assertEqual(self.window.appearance['theme'],name);self.assertTrue(self.window.theme_buttons[name].isChecked());self.assertEqual(Library(self.root/'lib').settings['appearance']['theme'],name)
        self.window.reset_appearance();self.assertEqual(self.window.appearance,DEFAULT)
    def test_background_copy_and_remove(self):
        p=self.fixture();target=import_background(self.window.store.root,p);p.unlink();self.assertTrue(target.is_file());self.window.change_appearance(background=True);self.assertFalse(self.window.backdrop.original.isNull());self.window.appearance_sliders['blur'].setValue(20);self.app.processEvents();self.assertLess(self.window.backdrop.soft.width(),self.window.backdrop.original.width());self.window.remove_background();self.assertFalse(target.exists());self.assertFalse(self.window.appearance['background'])
    def test_invalid_image(self):
        p=self.root/'bad.png';p.write_bytes(b'not an image')
        with self.assertRaises(ValueError):import_background(self.window.store.root,p)
        self.assertFalse(background_path(self.window.store.root).exists())
if __name__=='__main__':unittest.main()
