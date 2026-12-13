"""Exercise the Qt backdrop independently from the Tk Studio controller."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QImage, QColor
except ImportError:
    if __name__ == '__main__':
        raise
    raise unittest.SkipTest('PySide6 unavailable; run desktop CI for Qt tests')

from appearance import THEMES, DEFAULT, background_path
from appearance_qt import Backdrop, import_background
from library_store import Library


class AppearanceQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Library(self.root / 'lib')
        self.backdrop = Backdrop(self.store.root)
        self.addCleanup(self.backdrop.close)

    def test_theme_persistence(self):
        for name in THEMES:
            self.backdrop.set_appearance({'theme': name})
            self.store.settings['appearance'] = self.backdrop.prefs
            self.store.save()
            self.assertEqual(Library(self.store.root).settings['appearance']['theme'], name)
        self.backdrop.set_appearance(DEFAULT)
        self.assertEqual(self.backdrop.prefs, DEFAULT)

    def test_background_copy_and_remove(self):
        path = self.root / 'sample.png'
        image = QImage(100, 80, QImage.Format_RGB32)
        image.fill(QColor('#178caa'))
        self.assertTrue(image.save(str(path)))
        target = import_background(self.store.root, path)
        path.unlink()
        self.assertTrue(target.is_file())
        self.backdrop.set_appearance({'background': True, 'blur': 20})
        self.assertFalse(self.backdrop.original.isNull())
        self.assertLess(self.backdrop.soft.width(), self.backdrop.original.width())
        target.unlink()
        self.backdrop.set_appearance({'background': False})
        self.assertTrue(self.backdrop.original.isNull())
        self.assertFalse(self.backdrop.prefs['background'])

    def test_invalid_image(self):
        path = self.root / 'bad.png'
        path.write_bytes(b'not an image')
        with self.assertRaises(ValueError):
            import_background(self.store.root, path)
        self.assertFalse(background_path(self.store.root).exists())


if __name__ == '__main__':
    unittest.main()
