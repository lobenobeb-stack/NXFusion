"""Run Studio's actual theme controls in an isolated Tk window."""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from studio import DEFAULT, THEMES, Studio, load_state


def button(parent, label):
    for child in parent.winfo_children():
        if isinstance(child, tk.Button) and child.cget('text') == label:
            return child
        found = button(child, label)
        if found is not None:
            return found


@unittest.skipIf(sys.platform.startswith('linux') and not os.getenv('DISPLAY'), 'Run under xvfb-run')
class StudioAppearance(unittest.TestCase):
    def test_theme_navigation_and_wallpaper(self):
        with tempfile.TemporaryDirectory() as temp:
            window = Studio(Path(temp) / 'lib')
            try:
                window.show('Appearance')
                for name, colors in THEMES.items():
                    button(window.content, name).invoke()
                    window.update_idletasks()
                    self.assertEqual(window.page, 'Appearance')
                    self.assertEqual(tuple(window.palette), colors)
                    self.assertEqual(load_state(window.path)['theme'], name)
                source = Path(temp) / 'photo.png'
                Image.new('RGB', (120, 60), 'navy').save(source)
                with patch('studio.filedialog.askopenfilename', return_value=str(source)):
                    button(window.content, 'Choose wallpaper').invoke()
                source.unlink()
                self.assertTrue(Path(load_state(window.path)['wallpaper']).is_file())
                window.set_slider('blur', 20)
                self.assertEqual(load_state(window.path)['blur'], 20)
                button(window.content, 'Remove wallpaper').invoke()
                self.assertEqual(load_state(window.path)['wallpaper'], '')
                button(window.content, 'Reset appearance').invoke()
                for key in ('theme', 'accent', 'wallpaper', 'dim', 'blur'):
                    self.assertEqual(load_state(window.path)[key], DEFAULT[key])
            finally:
                window.close()
