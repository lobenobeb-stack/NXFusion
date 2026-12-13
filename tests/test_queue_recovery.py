import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from fusioncore.build_queue import BuildQueue, Selection, MAX_BYTES


class Recovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.store = self.root / 'build-queue'
        self.file = self.store / 'queue.json'
        self.a = Selection(str(self.root / 'a.nup'), '', 'Auto', str(self.root), 'mac', 'ios')
        self.b = Selection(str(self.root / 'b.nsp'), '', 'v0', str(self.root), 'windows', 'a15')

    def open(self):
        queue = BuildQueue(self.store)
        self.addCleanup(queue.close)
        return queue

    def test_interrupted_reordered_and_failed(self):
        q = self.open()
        keys = str(self.root / 'private.keys')
        q.add('do not persist this label', lambda: keys, self.a)
        q.add('B', lambda: keys, self.b)
        q.move(1, -1)
        q.take()
        self.assertNotIn('private.keys', self.file.read_text())
        self.assertNotIn('persist', self.file.read_text())
        with self.assertRaises(RuntimeError):
            BuildQueue(self.store)
        q.close()
        q = self.open()
        self.assertIsNone(q.active)
        self.assertEqual([i.selection for i in q.pending], [self.b, self.a])
        self.assertIsNone(q.take().work)
        q.finish(False)
        q.close()
        q = self.open()
        self.assertTrue(q.retry_failed())
        self.assertEqual(q.take().selection, self.b)
        q.finish(True)
        q.remove(0)
        q.close()
        self.assertFalse(self.open().pending)

    def test_reject_untrusted_state(self):
        q = self.open()
        q.add('A', Mock(), self.a)
        q.close()
        data = json.loads(self.file.read_text())
        spec = data['pending'][0]
        bad = [dict(data, pending=[dict(spec, **kw)]) for kw in (
            dict(keys='keys'), dict(source='../x'), dict(target='other'), dict(version='v1\n'),
            dict(title=['x']), dict(backend='command'))]
        bad.extend([dict(data, pending=[spec] * 65), dict(data, schema=True), dict(data, active=42)])
        for raw in [b'{' , b' ' * (MAX_BYTES+1), *[json.dumps(d).encode() for d in bad]]:
            self.file.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.open()
            self.assertEqual(raw, self.file.read_bytes())

    def test_write_failure_preserves_pending(self):
        q = self.open()
        q.add('A', Mock(), self.a)
        before = self.file.read_bytes()
        with patch('fusioncore.build_queue.os.replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                q.take()
            self.assertIsNone(q.active)
            self.assertEqual(q.pending[0].selection, self.a)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.store.iterdir()), ['build.lock','queue.json'])

    @unittest.skipIf(sys.platform.startswith('linux') and not os.getenv('DISPLAY'), 'Requires Xvfb')
    def test_studio_reopens_paused_and_confirms_key_again(self):
        from studio import Studio
        Path(self.b.source).touch()
        q = self.open()
        q.add('B', Mock(), self.b)
        q.take()
        q.close()
        ui = Studio(self.root)
        self.addCleanup(ui.destroy)
        ui.show('Queue')
        self.assertFalse(ui.queue_active)
        with (patch.object(sys, 'platform', 'win32'),
              patch('studio.messagebox.askyesno', side_effect=[False, True, True]),
              patch('studio.filedialog.askopenfilename', side_effect=['', 'local.keys']),
              patch('fusioncore.next_windows.build', return_value=self.root) as build,
              patch.object(ui, 'run') as run):
            ui.start_queue()
            ui.start_queue()
            run.assert_not_called()
            self.assertIsNone(ui.build_queue.active)
            ui.start_queue()
            run.assert_called_once()
            run.call_args.args[1]()
            self.assertEqual(build.call_args.args[1:], (self.b.source, '', 'v0', str(self.root)))
            self.assertEqual(build.call_args.kwargs['chip'], 'a15')
            self.assertEqual(build.call_args.kwargs['keys'], 'local.keys')
            self.assertNotIn('local.keys', self.file.read_text())
