"""Exercise the real Tk workspace with isolated local preferences and test files."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from fusioncore import desktop
from studio import Studio, load_state, save_state


def control(widget, name):
    for child in widget.winfo_children():
        if isinstance(child, desktop.Action) and child.text == name:
            return child
        found = control(child, name)
        if found is not None:
            return found


class LocalArt(unittest.TestCase):
    def test_all_generated_panorama_variants(self):
        from fusioncore.desktop_art import landscape
        for seed in range(48):
            self.assertEqual(landscape(seed).size,(1600,640))

    def test_local_images_and_broken_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'wide.png'
            source.write_bytes(b'not a photo')
            game = dict(id='one', name='Climb', cover=str(source))
            first = desktop.picture(game, (170, 90), {}, False)
            self.assertEqual(first.size, (170, 90))
            self.assertEqual(first.tobytes(), desktop.picture(game, first.size, {}, False).tobytes())
            Image.new('RGB', (80, 120), '#4080F0').save(source)
            image = desktop.picture(game, first.size, {}, False)
            self.assertEqual(image.getpixel((100, 50)), (64, 128, 240, 255))
            self.assertEqual(image.getpixel((0, 0))[-1], 0)

    def test_preferences_are_backward_compatible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'prefs.json'
            save_state(path, dict(theme='Ocean', desktop_view='Broken', classic_layout='false'))
            prefs = load_state(path)
            self.assertEqual(prefs['theme'], 'Ocean')
            self.assertEqual(prefs['desktop_view'], 'Grid')
            self.assertFalse(prefs['classic_layout'])


@unittest.skipIf(sys.platform.startswith('linux') and not os.getenv('DISPLAY'), 'Run under xvfb-run')
class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = Studio(self.root)
        self.errors = []
        self.ui.report_callback_exception = lambda kind, error, tb: self.errors.append(error)
        self.ui.geometry('940x670')
        self.addCleanup(self.ui.destroy)
        self.ui.update()

    def tearDown(self):
        self.assertFalse(self.errors, self.errors)

    def settle(self, wait_for_art=False):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.ui.update()
            view = self.ui.library_view
            if view.pending is None and (not wait_for_art or not view.jobs):
                self.ui.update_idletasks()
                return
            time.sleep(.01)
        self.fail('Desktop did not finish updating')

    def games(self, count):
        src = self.root / 'test.nup'
        src.touch()
        self.ui.data['games'] = [dict(name=f'Alpine {i:03}', version='v1', id=str(i),
                                  title_id=f'{i:016x}', module=str(src)) for i in range(count)]
        self.ui.show('Library')
        self.settle()
        return self.ui.library_view

    def test_build_progress_is_per_phase(self):
        from fusioncore.windows_build import integrity_line
        ui = self.ui
        ui.show('Build')
        def log(line):
            ui.after_cancel(ui.poll_id)
            ui.events.put(('line',line))
            ui.poll()
            ui.update_idletasks()
        log(integrity_line(1000, 400, 0, 1))
        self.assertEqual(ui.build_percent.get(),40)
        self.assertIn('Checking input',ui.stage.get())
        log('[RomFS] 1073741824/4294967296 bytes | Unpacking | 87.3 MiB/s')
        self.assertEqual(ui.build_percent.get(),25)
        self.assertIn('1.00 / 4.00 GiB',ui.stage.get())
        self.assertIn('87.3 MiB/s',ui.stage.get())
        log('[14:58:50] [1/6] unpack v262144 · unpacking: 1,073,741,824, 0:30')
        self.assertEqual(ui.build_percent.get(),25)
        log('[14:59:24] [2/6] next stage')
        self.assertEqual(ui.build_percent.get(),0)
        self.assertIn('next stage',ui.stage.get())

    def test_navigation_and_backend(self):
        ui = self.ui
        self.assertIsInstance(ui.library_view, desktop.Library)
        ui.find_game()
        view = self.games(4)
        view.choose(2)
        launch = control(view.hero, 'Build game')
        self.assertIsNotNone(launch)
        launch.invoke()
        ui.update()
        self.assertEqual(ui.page, 'Build')
        self.assertEqual(ui.vars['Game name'].get(), 'Alpine 002')
        self.assertEqual(ui.vars['Update version'].get(), 'v1')
        for host, method, name in [('win32', 'start_next_windows', 'Build IPA'),
                                   ('darwin', 'start_mac077', 'Build game')]:
            with patch.object(desktop.sys, 'platform', host), patch.object(ui, method) as build:
                ui.show('Build')
                control(ui.content, name).invoke()
                build.assert_called_once_with()
                control(ui.content, 'Add to queue').invoke()
                build.assert_called_with(enqueue=True)
        control(ui.content, 'Advanced tools').invoke()
        self.assertEqual(ui.page, 'Advanced')
        self.assertEqual(ui.vars['Game name'].get(), 'Alpine 002')
        with patch('studio.filedialog.askopenfilename', return_value=str(self.root / 'next.nup')):
            ui.pick('Executable')
        self.assertEqual(ui.vars['Title ID'].get(), '')
        self.assertEqual(ui.vars['Update version'].get(), 'Auto')
        self.assertIsNone(ui.selected)
        ui.toggle_layout()
        self.assertTrue(load_state(ui.path)['classic_layout'])
        self.assertIsNone(ui.topbar)
        ui.toggle_layout()
        self.assertIsInstance(ui.library_view, desktop.Library)
        self.assertFalse(ui.console.winfo_manager())

    def test_grid_keyboard_filters_and_virtualization(self):
        ui = self.ui
        view = self.games(320)
        view.key(SimpleNamespace(keysym='End'))
        self.settle(True)
        self.assertEqual(ui.selected, '319')
        self.assertGreater(view.canvas.yview()[0], 0)
        self.assertLess(len(view.visible), 40)
        self.assertLessEqual(len(view.cache), 48)
        view.key(SimpleNamespace(keysym='f'))
        view.set_filter('Favorites')
        self.settle()
        self.assertEqual([g['id'] for g in view.games], ['319'])
        view.set_view('List')
        self.settle()
        self.assertEqual(view.columns, 1)
        ui.find_game()
        ui.search.set('missing')
        self.settle()
        self.assertIsNone(view.selected())
        control(view.hero, 'Clear filters').invoke()
        self.settle()
        self.assertEqual(len(view.games), 320)
        self.assertEqual(load_state(ui.path)['desktop_view'], 'List')
        ui.show('Network')
        ui.show('Library')
        self.settle(True)
        self.assertEqual(ui.library_view.view, 'List')

    def test_add_game_from_empty_library(self):
        import tkinter as tk
        from tests.test_studio_appearance import button
        self.settle()
        ui=self.ui
        source=self.root/'Summit.nup'
        source.touch()
        control(ui.library_view.hero,'+ Add first game').invoke()
        ui.update()
        dialog=next(c for c in ui.winfo_children() if isinstance(c,tk.Toplevel))
        with patch('studio.filedialog.askopenfilename',return_value=str(source)), patch('studio.messagebox.showerror') as err:
            button(dialog,'Browse').invoke()
            button(dialog,'+  Artwork and game settings').invoke()
            button(dialog,'Save game').invoke()
            err.assert_not_called()
        self.settle(True)
        self.assertEqual(ui.library_view.selected()['name'],'Summit')
        self.assertEqual(load_state(ui.path)['games'][0]['module'],str(source))
        self.assertFalse(ui.library_view.failed_art)

    def test_action_uses_real_link_and_handles_missing_file(self):
        view = self.games(1)
        output = self.root/'candidate.ipa'
        output.touch()
        game = view.selected()
        game['artifact'] = str(output)
        view.refresh()
        self.settle()
        with patch.object(self.ui, 'export_phone') as export:
            control(view.hero, 'Export to iPhone').invoke()
            export.assert_called_once_with(game)
        output.unlink()
        self.assertEqual(desktop.primary(game), 'Build game')
        Path(game['module']).unlink()
        self.assertEqual(desktop.primary(game), 'Locate files')
        view.refresh()
        self.ui.show('Queue')
        self.ui.update()
        self.assertFalse(view.jobs)


@unittest.skipIf(sys.platform.startswith('linux') and not os.getenv('DISPLAY'), 'Run under xvfb-run')
class Startup(unittest.TestCase):
    def test_setup_window_cold_warm_and_failure(self):
        import bootstrap
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            calls=[]
            def run(cmd, **kwargs):
                calls.append(cmd[1])
                if cmd[1:3] == ['-m', 'venv']:
                    python=bootstrap.interpreter(base)
                    python.parent.mkdir(parents=True,exist_ok=True)
                    python.touch()
                return subprocess.CompletedProcess(cmd,0)
            python,_=bootstrap.prepare_window(base,run)
            self.assertEqual(python,bootstrap.interpreter(base))
            self.assertEqual(calls,['-m','-m','-I'])
            calls.clear()
            bootstrap.prepare_window(base,run)
            self.assertEqual(calls,['-I'])
            def fail(cmd, **kwargs):
                raise OSError('dependency unavailable')
            with self.assertRaisesRegex(OSError,'dependency unavailable'):
                bootstrap.prepare_window(base,fail)
            self.assertFalse((base/'studio-requirements.sha256').exists())

    def test_closing_releases_tk_on_owner_thread(self):
        import weakref
        with tempfile.TemporaryDirectory() as tmp:
            window=Studio(Path(tmp))
            window.update()
            window.show('Network')
            window.update()
            references=[weakref.ref(item) for item in (window,window.search,window.status)]
            window.destroy()
            del window
            # Waiting for a later collection risks finalization by an art worker.
            self.assertTrue(all(ref() is None for ref in references))
