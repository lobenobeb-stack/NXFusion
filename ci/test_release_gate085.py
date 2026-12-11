import unittest
from ci import release_gate085 as g
SHA='a'*40

def run(**kw):
    return dict({'id':1,'head_sha':SHA,'head_branch':'main','event':'push','created_at':'2026-12-11T01:00:00Z','run_attempt':1,'status':'completed','conclusion':'success'},**kw)

def job(name,**kw):return dict({'name':name,'status':'completed','conclusion':'success'},**kw)

class GateTests(unittest.TestCase):
    def test_wrong_commit(self):self.assertIsNone(g.latest_run([run(head_sha='b'*40)],SHA,'main'))
    def test_wrong_branch_or_pr(self):self.assertIsNone(g.latest_run([run(head_branch='dev'),run(event='pull_request')],SHA,'main'))
    def test_latest_failure(self):self.assertEqual(g.latest_run([run(),run(id=2,conclusion='failure')],SHA,'main')['id'],2)
    def test_attempt(self):self.assertEqual(g.latest_run([run(),run(run_attempt=2)],SHA,'main')['run_attempt'],2)
    def test_missing_run(self):self.assertIsNotNone(g.verify_run(None,[],('x',)))
    def test_cancelled(self):self.assertIsNotNone(g.verify_run(run(conclusion='cancelled'),[],('x',)))
    def test_running(self):self.assertIsNotNone(g.verify_run(run(status='in_progress',conclusion=None),[],('x',)))
    def test_missing_job(self):self.assertIsNotNone(g.verify_run(run(),[job('x')],('x','y')))
    def test_skipped_job(self):self.assertIsNotNone(g.verify_run(run(),[job('x',conclusion='skipped')],('x',)))
    def test_duplicate_job(self):self.assertIsNotNone(g.verify_run(run(),[job('x'),job('x')],('x',)))
    def test_all_good(self):self.assertIsNone(g.verify_run(run(),[job('x'),job('y')],('x','y')))
    def test_evaluate(self):
        names=[n for v in g.REQUIRED.values() for n in v]
        def get(path):
            if '/workflows/' in path:return {'workflow_runs':[run()], 'total_count':1}
            self.assertIn('/attempts/1/jobs',path);return {'jobs':[job(n) for n in names],'total_count':len(names)}
        r=g.evaluate(SHA,'main',get);self.assertTrue(r['ci_ready']);self.assertFalse(r['gameplay_verified'])
    def test_empty(self):self.assertFalse(g.evaluate(SHA,'main',lambda _: {'workflow_runs':[],'total_count':0})['ci_ready'])
    def test_truncated(self):
        with self.assertRaises(RuntimeError):g.evaluate(SHA,'main',lambda _: {'workflow_runs':[run()],'total_count':101})

if __name__=='__main__':unittest.main()
