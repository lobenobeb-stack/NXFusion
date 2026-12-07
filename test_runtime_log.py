import sys, unittest, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_log import analyze
C='a'*40
BOOT='[dm] build: commit aaaaaaaaaaaa+dirty, shader chain 98a8b8331137, profile 0100183010F12000'
class LogTests(unittest.TestCase):
    def test_empty(self): self.assertIsNone(analyze([])['engine_revision'])
    def test_revision(self): self.assertTrue(analyze([BOOT],C)['revision_matches'])
    def test_stale(self): self.assertFalse(analyze([BOOT],'b'*40)['revision_matches'])
    def test_timing(self):
        r=analyze([BOOT,'timing up to frame 300: frame time p50 16.71 / p95 18.88 / max 764.95 ms','timing up to frame 600: frame time p50 16.76 / p95 18.49 / max 21.52 ms']); self.assertEqual(r['last_frame'],600); self.assertEqual(r['max_frame_ms'],764.95)
    def test_memory(self):
        r=analyze(['memory up to frame 300: resident 123 MB, GPU allocated 300 MB; headroom to the system memory limit 999 MB','memory up to frame 600: resident 125 MB, GPU allocated 321 MB; headroom to the system memory limit 800 MB']); self.assertEqual(r['peak_gpu_mb'],321);self.assertEqual(r['minimum_headroom_mb'],800)
    def test_events(self):
        r=analyze(['[RED] GPU address fault','memory pressure events warn 2, critical 1','on-screen up to frame 300: 284 frames; thermal 2']);self.assertEqual((r['red_lines'],r['gpu_fault_lines'],r['memory_warning_count'],r['critical_memory_count'],r['thermal_peak']),(1,1,2,1,2))
    def test_privacy(self):
        r=analyze([BOOT,'Metal device Apple A20 Pro GPU','[RED] /private/path/secret.key']);self.assertNotIn('/private',json.dumps(r));self.assertFalse(r['graphics_verified']);self.assertFalse(r['gameplay_verified'])
    def test_latest_boot(self): self.assertEqual(analyze([BOOT,'[RED] fault',BOOT])['red_lines'],0)
    def test_invalid_commit(self):
        with self.assertRaises(ValueError): analyze([], 'main')
if __name__=='__main__': unittest.main()
