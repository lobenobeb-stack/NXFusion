import tempfile
import unittest
from pathlib import Path

from fusioncore.mobile_cache import object_key, persist, restore


class Cache(unittest.TestCase):
    def test_reuse_corruption_and_invalidation(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            source, target = cache/'guest.cpp', cache/'guest.o'
            source.write_bytes(b'input')
            key = object_key('clang', ['-O2'], [source])
            self.assertFalse(restore(cache, key, target))
            target.write_bytes(b'compiled')
            persist(cache, key, target)
            target.write_bytes(b'')
            self.assertTrue(restore(cache, key, target))
            self.assertEqual(target.read_bytes(), b'compiled')
            (cache/(key+'.obj')).write_bytes(b'0'*80)
            self.assertFalse(restore(cache, key, target))
            self.assertNotEqual(key, object_key('clang', ['-O1'], [source]))
            self.assertNotEqual(key, object_key('other', ['-O2'], [source]))
            source.write_bytes(b'changed')
            self.assertNotEqual(key, object_key('clang', ['-O2'], [source]))
