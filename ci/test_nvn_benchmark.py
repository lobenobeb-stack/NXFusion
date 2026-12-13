from pathlib import Path
import tempfile
import unittest

from ci.nvn_benchmark import compare, summary


class Benchmark(unittest.TestCase):
    def test_outputs_must_match_exactly(self):
        with tempfile.TemporaryDirectory() as path:
            a,b = Path(path)/'a', Path(path)/'b'
            payload = bytes(range(3*(16+4*4*4)))
            a.write_bytes(payload)
            b.write_bytes(payload)
            self.assertEqual(len(compare(a,b,4,4)),64)
            for different in (payload[:-1],payload+b'0',bytes(len(payload)),bytes([1])+payload[1:],
                              payload[:17]+bytes([0])+payload[18:]):
                b.write_bytes(different)
                self.assertRaises(ValueError,compare,a,b,4,4)

    def test_percentiles_and_frame_rate(self):
        runs = [dict(startup_ns=1250000,peak_rss_bytes=1024,
                     samples_ns=[[10000,i*1000000] for i in range(1,21)])]
        result = summary(runs)
        self.assertEqual(result['median_frame_ms'],10.5)
        self.assertAlmostEqual(result['cpu_frames_per_second'],1000/10.5)
        self.assertEqual(result['p95_frame_ms'],19)
        self.assertEqual(result['median_untile_ms'],0.01)
        self.assertEqual(result['median_startup_ms'],1.25)
