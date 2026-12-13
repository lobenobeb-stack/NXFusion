from pathlib import Path
import sys
import tempfile
import unittest
from fusioncore.auto_input import detect
from fusioncore.build import BuildError
from fusioncore.next_windows import package_input
from fusioncore.package_identity import identify
from tests.test_nup069 import fixture

# Simulate only the package-reader boundary in a separate Python process.
# Each file is a synthetic list of metadata rows. No encrypted inputs.
READER = """
from contextlib import contextmanager
import json

class Reader:
    def contents(self, paths):
        return {p: json.loads(p.read_text()) for p in paths}

@contextmanager
def package_reader(*args):
    yield Reader()

def scan_nsps(folder, contents, want):
    metadata = contents(list(folder.glob('*.nsp')))
    versions = [(v,p) for p,rows in metadata.items() for kind,tid,v in rows if kind=='Patch']
    return 0x0100000000000000, dict(updates=versions, base_version=0)

def nsp_versions(family):
    return ['v0'] + ['v'+str(v) for v,p in family['updates']]
"""


class Metadata(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root/'Game'
        self.folder.mkdir()

    def test_appledouble_and_mixed(self):
        source = fixture(self.folder/'not-a-title.NUP')
        for name in ('._not-a-title.NUP', '._Other.NSP'):
            (self.folder/name).touch()
        self.assertFalse(package_input(self.folder))
        self.assertEqual(detect(self.folder)['source'], source)
        (self.folder/'other.XCZ').touch()
        with self.assertRaises(BuildError):
            detect(self.folder)

    def test_invalid_dump_version(self):
        (self.folder/'base').mkdir()
        (self.folder/'updates'/'4294967296').mkdir(parents=True)
        with self.assertRaisesRegex(BuildError, '32-bit'):
            detect(self.folder)

    def test_content_conflicts(self):
        import json
        (self.root/'scripts').mkdir()
        (self.root/'scripts/build_ipa_from_nsp.py').write_text(READER)
        key = self.root/'fake-input'
        key.touch()
        def read():
            return identify(self.root,sys.executable,None,self.folder,key,log=lambda s:None)
        title=0x0100000000000000
        base=['Application',title,0]
        update=['Patch',title+0x800,65536]
        dlc=['AddOnContent',title+0x1001,1]
        (self.folder/'misleading [v999].nsp').write_text(json.dumps([base, update, dlc]))
        self.assertEqual(read()['version'],'v65536')
        for duplicate in (base,update,dlc,['Application',title,123],['Patch',title+0x800,0]):
            (self.folder/'duplicate.nsp').write_text(json.dumps([duplicate]))
            with self.assertRaisesRegex(BuildError,'Conflicting package'):
                read()
