"""Real miniature Git histories exercise the isolation and merge guardrails."""
import tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from fusioncore import source_sync as s, managed_upstream as m
from fusioncore.build import BuildError
from tests.test_nup069 import fixture, TID


def g(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.STDOUT,text=True).strip()


def history(root, conflict=False):
    root.mkdir();g(root,'init','-b','main');g(root,'config','user.name','Test');g(root,'config','user.email','test@example.invalid');g(root,'config','commit.gpgsign','false')
    for name in ('LICENSE','scripts/build_ipa_from_nsp.py','dm/host/test.c','common.txt'):
        f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('original '+root.name+'\n')
    g(root,'add','.');g(root,'commit','-m','shared base');base=g(root,'rev-parse','HEAD')
    g(root,'checkout','-b','windows')
    for name in ('win/build_ipa_windows.py','win/doctor.py','win/toolchain.py'):
        f=root/name;f.parent.mkdir(exist_ok=True);f.write_text('windows\n')
    if conflict:(root/'common.txt').write_text('windows change\n')
    g(root,'add','.');g(root,'commit','-m','windows integration');w=g(root,'rev-parse','HEAD')
    g(root,'checkout','-b','upstream',base)
    f=root/'dm/games/040091C0232EE000/game.tsv';f.parent.mkdir(parents=True);f.write_text('name\tSynthetic new game\nbuild\tv262144\t1.0\tmain='+'aa'*16+'\n')
    if conflict:(root/'common.txt').write_text('upstream change\n')
    g(root,'add','.');g(root,'commit','-m','upstream game');u=g(root,'rev-parse','HEAD')
    return w,u


class SourceSyncTests(unittest.TestCase):
    def test_real_merge_and_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);repo=base/'repo';w,u=history(repo)
            args=dict(windows_repo=str(repo),upstream_repo=str(repo),windows_pin=w,upstream_pin=u)
            out=s.prepare(base/'app',lambda _:None,**args)
            self.assertTrue((out/'win/doctor.py').is_file());self.assertTrue((out/'dm/games/040091C0232EE000/game.tsv').is_file())
            self.assertEqual(s.prepare(base/'app',lambda _:None,**args),out)
            self.assertFalse(s.verify(out,w,u)['windows_verified'])
            (out/'common.txt').write_text('local edit')
            with self.assertRaisesRegex(BuildError,'local changes'):s.prepare(base/'app',lambda _:None,**args)
            self.assertEqual(g(repo,'rev-parse','HEAD'),u)
    def test_conflict_keeps_stable_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);repo=base/'repo';w,u=history(repo,True);cache=base/'app/upstream-runtimes';cache.mkdir(parents=True);stable=cache/w;stable.mkdir();(stable/'keep').write_text('untouched')
            logs=[]
            with self.assertRaisesRegex(BuildError,'merge failed'):s.prepare(base/'app',logs.append,windows_repo=str(repo),upstream_repo=str(repo),windows_pin=w,upstream_pin=u)
            self.assertTrue(any('common.txt' in line for line in logs));self.assertEqual(list(cache.iterdir()),[stable]);self.assertEqual((stable/'keep').read_text(),'untouched')
    def test_unrelated_histories_stop(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);a=base/'a';b=base/'b';w,_=history(a);_,u=history(b,True)
            with self.assertRaisesRegex(BuildError,'No shared Git history'):s.prepare(base/'app',lambda _:None,windows_repo=str(a),upstream_repo=str(b),windows_pin=w,upstream_pin=u)
            self.assertEqual(list((base/'app/upstream-runtimes').iterdir()),[])
    def test_sync_route_only_on_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);p=base/'game.nup';fixture(p,placeholder=False);profile={'name':'Synthetic','builds':{'v0':{'display':'1.0'}}}
            with patch.object(m.sys,'platform','win32'),patch.object(s,'prepare',return_value=base) as sync,patch.object(m,'managed_runtime',return_value=base) as stable,patch.object(m,'registered_version',return_value=profile),patch.object(m,'audit',return_value={'blockers':[],'warnings':[]}),patch.object(m.windows_build,'build',return_value=base/'job') as compile:
                m.build(base,p,TID,'v0',base/'out',log=lambda _:None,source_sync=True)
                sync.assert_called_once();stable.assert_not_called();self.assertFalse(compile.call_args.kwargs['experimental'])
                m.build(base,p,TID,'v0',base/'out',log=lambda _:None)
                stable.assert_called_once();self.assertEqual(sync.call_count,1)
    def test_sync_failure_does_not_compile_or_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);p=base/'game.nup';fixture(p,placeholder=False)
            with patch.object(m.sys,'platform','win32'),patch.object(s,'prepare',side_effect=BuildError('conflict')),patch.object(m,'managed_runtime') as stable,patch.object(m.windows_build,'build') as compile:
                with self.assertRaisesRegex(BuildError,'conflict'):m.build(base,p,TID,'v0',base/'out',log=lambda _:None,source_sync=True)
                stable.assert_not_called();compile.assert_not_called()
