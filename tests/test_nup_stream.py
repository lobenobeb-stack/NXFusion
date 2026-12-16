"""Synthetic checkpoints only. The pinned engine comparison lives in ci.nup_compat."""
import hashlib
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stdout

from fusioncore import nup_stream as stream
from fusioncore.history import recent_jobs
from fusioncore.release import NAME, VERSION


class StreamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.resume = self.root / 'resume' / 'input-identity'
        self.dest = self.root / 'RomFS.img'
        self.source = self.root / 'synthetic.nup'
        self.raw = b'0123456789AB' * 200000
        self.source.write_bytes(b'metadata' + self.raw)
        self.record = (b'test', len(self.raw), hashlib.sha256(self.raw).digest(), 8, len(self.raw), 0)
        self.nup = SimpleNamespace(files=[self.record], path=self.source, toc_sha=b'toc')
        self.image = SimpleNamespace(HEAD=SimpleNamespace(size=4), ENT=SimpleNamespace(size=1), layout=lambda e, end: (b'head', b'table!'))
        self.pack = SimpleNamespace(Error=ValueError, romfs_image=self.image, LZ4B=2)
        self.output = io.StringIO()
        capture = redirect_stdout(self.output)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)

    def write(self):
        entries = [[b'', 0, True, 1, 1], [b'test', 0, False, 0, 0]]
        part = stream.write_image(self.pack, self.nup, entries, self.dest, self.resume)
        self.assertEqual(entries[1][3:], [4, len(self.raw)])
        self.assertEqual(Path(part).read_bytes(), b'head' + self.raw + b'table!')
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.resume.iterdir()))

    def interrupt(self):
        def cancel(*args):
            yield self.raw[:stream.CHUNK]
            raise InterruptedError
        with patch.object(stream, 'decode', cancel), self.assertRaises(InterruptedError):
            self.write()
        partial, = self.resume.glob('*.partial')
        self.assertEqual(partial.stat().st_size, stream.CHUNK + 4)
        self.assertFalse(self.dest.exists())
        self.assertFalse(Path(str(self.dest)+'.part').exists())
        return partial

    def test_resume_raw_offset_and_verify(self):
        self.interrupt()
        with patch.object(stream, 'decode', wraps=stream.decode) as read:
            self.write()
            self.assertEqual(read.call_args.args[-1], stream.CHUNK)
        self.assertIn('Reused 1,048,576 bytes', self.output.getvalue())
        self.assertIn('2400000/2400000 bytes | Verified', self.output.getvalue())

    def test_damaged_prefix_is_rebuilt(self):
        partial = self.interrupt()
        with partial.open('r+b') as file:
            file.seek(8)
            file.write(b'bad')
        with patch.object(stream, 'decode', wraps=stream.decode) as read:
            self.write()
            self.assertEqual([c.args[-1] for c in read.call_args_list], [stream.CHUNK, 0])
        self.assertNotIn('Reused', self.output.getvalue())

    def test_complete_entry_checked_and_stale_tail_removed(self):
        partial = self.interrupt()
        partial.write_bytes(b'junk' + self.raw + b'trailing garbage')
        with patch.object(stream, 'decode', side_effect=AssertionError):
            self.write()

    def test_bad_input_never_publishes(self):
        self.interrupt()
        self.source.write_bytes(b'x' * (len(self.raw)+8))
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.write()
        self.assertFalse(Path(str(self.dest)+'.part').exists())

    def test_low_storage_before_copy(self):
        with patch.object(stream.shutil, 'disk_usage', return_value=SimpleNamespace(free=11)):
            with self.assertRaisesRegex(ValueError, 'Insufficient space'):
                self.write()
        self.assertEqual(next(self.resume.iterdir()).stat().st_size, 0)

    def test_hard_link_not_modified(self):
        partial = self.interrupt()
        other = self.root / 'other'
        other.hardlink_to(partial)
        before = other.read_bytes()
        with self.assertRaises(OSError):
            self.write()
        self.assertEqual(other.read_bytes(), before)

    def test_stream_bounds_and_truncation(self):
        chunks = list(stream.blocks(io.BytesIO(self.raw), len(self.raw)))
        self.assertEqual(max(map(len, chunks)), 1 << 20)
        with self.assertRaises(EOFError):
            list(stream.blocks(io.BytesIO(b'x'), 2))

    def test_non_nup_writer_unchanged(self):
        self.image.write = original = Mock(return_value='original')
        self.pack.Nup = type('Nup', (), {})
        stream.install(self.pack, self.resume)
        self.assertEqual(self.image.write([], 'a', bytes), 'original')
        original.assert_called_once_with([], 'a', bytes)

    def test_checkpoint_scope(self):
        path = stream.checkpoint_path(self.root, {'sha256':'one'}, 'engineA')
        self.assertEqual(path, stream.checkpoint_path(self.root, {'sha256':'one'}, 'engineA'))
        self.assertNotEqual(path, stream.checkpoint_path(self.root, {'sha256':'two'}, 'engineA'))
        self.assertNotEqual(path, stream.checkpoint_path(self.root, {'sha256':'one'}, 'engineB'))

    def test_versioned_history(self):
        for platform in ('Mac', 'Windows'):
            folder = self.root / f'{NAME}-{platform}-test'
            folder.mkdir()
            (folder/'build-report.json').write_text('{"schema":1,"status":"started"}')
        self.assertEqual(len(recent_jobs(self.root)), 2)
        self.assertEqual(VERSION, '0.99.0')
