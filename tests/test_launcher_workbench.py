import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from fusioncore.build_queue import BuildQueue
from console_library import filtered_games,has_build

class QueueTests(unittest.TestCase):
    def test_order_and_failure(self):
        q=BuildQueue()
        for name in ('A','B','C'):q.add(name,lambda:None)
        q.move(2,-1);q.remove(2)
        self.assertEqual(q.take().label,'A');self.assertIsNone(q.take())
        q.finish(False);self.assertEqual(q.history,[('A','Failed')])
        self.assertEqual(q.take().label,'C');q.finish(True);self.assertIsNone(q.take())
    def test_limit(self):
        q=BuildQueue()
        for i in range(64):q.add(str(i),lambda:None)
        with self.assertRaises(ValueError):q.add('extra',lambda:None)
    def test_built_first(self):
        with TemporaryDirectory() as tmp:
            artifact=Path(tmp)/'Test.ipa';artifact.touch()
            games=[{'id':'a','name':'A','artifact':''},{'id':'z','name':'Z','artifact':str(artifact)}]
            self.assertTrue(has_build(games[1]))
            self.assertEqual(filtered_games(games,['a'],order='Built first')[0]['id'],'z')
            artifact.unlink()
            self.assertFalse(has_build(games[1]))
