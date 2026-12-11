import unittest
from fusioncore.build import BuildError
from fusioncore.mac_programs079 import matching_version, program_args
from ci.upstream_watch079 import compare, inventory, PIN

ID='0400000000001001'
ID2='0100000000002000'
A='a'*32
B='b'*32

class Reader:
    def __init__(self, results): self.results=results; self.seen=[]
    def inspect(self,title,version):
        self.seen.append((title,version))
        value=self.results[version]
        if isinstance(value,Exception): raise value
        return {'modules':value}

class ProgramTests(unittest.TestCase):
    def setUp(self):
        self.d={'title':ID,'versions':['v2','v1']}
        self.p={'id':ID,'builds':{'v2':{'modules':{'main':A}},'v1':{'modules':{'main':B}}}}
    def test_preferred(self):
        r=Reader({'v2':{'main':A},'v1':{'main':B}})
        self.assertEqual(matching_version(r,self.d,self.p,'v1'),'v1')
        self.assertEqual(r.seen,[(ID,'v1')])
    def test_wrong_revision_falls_back(self):
        r=Reader({'v2':{'main':B},'v1':{'main':B}})
        self.assertEqual(matching_version(r,self.d,self.p,'v2'),'v1')
        self.assertEqual(r.seen,[(ID,'v2'),(ID,'v1')])
    def test_explicit_version_stays_explicit(self):
        d={'title':ID,'versions':['v2']}
        with self.assertRaisesRegex(BuildError,'differ'):
            matching_version(Reader({'v2':{'main':B}}),d,self.p,'v2')
    def test_corrupt_hash_not_ignored(self):
        r=Reader({'v2':BuildError('SHA-256 mismatch'),'v1':{'main':B}})
        with self.assertRaisesRegex(BuildError,'SHA-256'):
            matching_version(r,self.d,self.p,'v2')
        self.assertEqual(r.seen,[(ID,'v2')])
    def test_no_main_does_not_count(self):
        self.p['builds']['v2']={'modules':{}}
        r=Reader({'v1':{'main':B}})
        self.assertEqual(matching_version(r,self.d,self.p,'v2'),'v1')
    def test_wrong_profile_refused(self):
        self.p['id']=ID2
        with self.assertRaisesRegex(BuildError,'Exact registered'):
            matching_version(Reader({}),self.d,self.p,'v2')
    def test_sibling_module_mismatch(self):
        self.p['builds']['v2']['modules']['sdk']=A
        r=Reader({'v2':{'main':A},'v1':{'main':B}})
        self.assertEqual(matching_version(r,self.d,self.p,'v2'),'v1')
    def test_program_argument(self):
        self.assertEqual(program_args('game.nup',ID),['--program','1'])
        self.assertEqual(program_args('game.nup',ID2),[])
        self.assertEqual(program_args('game.xci',ID),[])
        with self.assertRaises(BuildError): program_args('game.nup','wrong')

class WatchTests(unittest.TestCase):
    def record(self,ident,hash='a'*40):
        return {'path':f'dm/games/{ident}/game.tsv','type':'blob','mode':'100644','sha':hash}
    def test_diff(self):
        old=inventory({'truncated':False,'tree':[self.record(ID)]})
        new=inventory({'truncated':False,'tree':[self.record(ID,'b'*40),self.record(ID2)]})
        d=compare(old,new,'c'*40)
        self.assertEqual(d['added'],[ID2]);self.assertEqual(d['changed'],[ID]);self.assertEqual(d['remaining_to_target'],998)
        self.assertEqual(d['gameplay_verified_by_this_scan'],0);self.assertFalse(d['automatic_engine_upgrade'])
    def test_truncated_tree(self):
        with self.assertRaises(ValueError):inventory({'truncated':True,'tree':[]})
    def test_duplicate(self):
        with self.assertRaises(ValueError):inventory({'truncated':False,'tree':[self.record(ID),self.record(ID)]})
    def test_link_refused(self):
        r=self.record(ID);r['mode']='120000'
        with self.assertRaises(ValueError):inventory({'truncated':False,'tree':[r]})
    def test_no_change(self):
        self.assertFalse(compare({ID:'a'*40},{ID:'a'*40},PIN)['candidate_requires_review'])

if __name__=='__main__':unittest.main()
