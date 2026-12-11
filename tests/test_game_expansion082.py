import tempfile, unittest
from pathlib import Path
from ci.game_expansion082 import audit,ADDED
class GameExpansionTests(unittest.TestCase):
    def test_counts_and_missing_profile(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            # Synthetic names, not actual commercial profile data.
            ids=set(ADDED)
            for prefix,count in [('0100',539),('0400',47)]:
                n=0
                while sum(x.startswith(prefix) for x in ids)<count:
                    ids.add(prefix+f'{n:012X}');n+=1
            for title in ids:
                f=root/'dm/games'/title/'game.tsv';f.parent.mkdir(parents=True);f.write_text('build\tv0\t1.0\tmain='+'a'*32+'\n')
            self.assertEqual(audit(root)['profile_count'],586)
            f=root/'dm/games'/ADDED[0]/'game.tsv';f.write_text('name\tMissing build\n')
            with self.assertRaisesRegex(ValueError,'main build'):audit(root)
            f.unlink()
            with self.assertRaisesRegex(ValueError,'directory set'):audit(root)
