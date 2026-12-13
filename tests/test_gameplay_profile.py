import tempfile, unittest
from pathlib import Path
from fusioncore.gameplay_profile import profile, compare

META=dict(title_id='0100000000000000',version='v0',device='test-device',os='test-os',
          resolution='1280x720',scene='same-route',settings_id='settings-v1',
          target_fps=60,capture_kind='gameplay',engine='fixture',revision='test1',outcome='completed')

class GameplayProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def trace(self,name,ms=16.667,n=450,drop=None,missing=None):
        p=self.root/name
        lines=['# kind: nvn-per-frame','frame\tname\tvalue']
        for f in range(n):
            lines.extend([f'{f}\t@frame_ms\t{ms}',f'{f}\t@lib_new\t0',f'{f}\t@pso_new\t1'])
            if f>=8:
                old=f-8
                lines.append(f'{old}\t@gpu_ms\t8')
                if old!=missing:lines.append(f'{old}\t@presented_ms\t{-1 if old==drop else ms}')
        p.write_text('\n'.join(lines)+'\n');return p
    def test_join_late_rows_and_trim(self):
        r=profile(self.trace('a'),META,warmup=120)
        self.assertEqual(r['frame_count'],330)
        self.assertEqual(r['on_screen']['unknown'],8)
        self.assertEqual(r['on_screen']['intervals']['samples'],322)
        self.assertEqual(r['capture_quality'],'adequate_samples')
        self.assertIsNone(r['on_screen']['interval_derived_fps'])
        self.assertEqual(r['timings']['gpu_ms']['mean_ms'],8)
        self.assertEqual(r['pipelines_created'],330)
    def test_drop_and_missing_not_fps(self):
        r=profile(self.trace('b',drop=150,missing=151),META,warmup=120)
        self.assertEqual(r['on_screen']['discarded'],1)
        self.assertEqual(r['on_screen']['unknown'],9)
        self.assertIsNone(r['on_screen']['interval_derived_fps'])
    def test_comparison_and_mismatch(self):
        a=self.trace('a',25);b=self.trace('b')
        r=compare(a,META,b,dict(META,revision='test2'),warmup=120)
        self.assertTrue(r['comparison_eligible'])
        self.assertLess(r['presentation_delta_ms']['p99'],0)
        self.assertFalse(r['overall_superiority_verified'])
        with self.assertRaisesRegex(ValueError,'Unmatched'):
            compare(a,META,b,dict(META,resolution='1920x1080'))
        with self.assertRaisesRegex(ValueError,'different captures'):compare(a,META,a,META)
    def test_synthetic_and_crash_not_eligible(self):
        a=self.trace('a');b=self.trace('b',25)
        self.assertFalse(compare(a,dict(META,capture_kind='synthetic'),b,dict(META,capture_kind='synthetic'))['comparison_eligible'])
        self.assertFalse(compare(a,META,b,dict(META,outcome='crashed'))['comparison_eligible'])
    def test_memory_and_thermal_log(self):
        log=self.root/'log'
        log.write_text('[nvn] on-screen up to frame 300: 292 frames, dropped 12 (discarded 2), p99 33.33 ms; footprint 2048 MiB; brightness 0.80; thermal 2\n')
        r=profile(self.trace('a'),META,log=log)
        self.assertEqual(r['whole_log_summary']['peak_footprint_mib'],2048)
        self.assertEqual(r['whole_log_summary']['max_thermal_state'],2)
    def test_malformed_values(self):
        for row in ('1\t@frame_ms\tnan','1\t@presented_ms\t-2','1\t@frame_ms\t1\n1\t@frame_ms\t2'):
            p=self.root/'bad';p.write_text('frame\tname\tvalue\n'+row+'\n')
            with self.assertRaises(ValueError):profile(p,META)
