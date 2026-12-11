import ctypes as c, hashlib, json, struct, sys, tempfile, unittest
from pathlib import Path
from fusioncore.nup_input import Nup, DIR, FILE, NONE, zstd_decode
from fusioncore.game_compat import SUPER, TOC, PKG
from fusioncore.independent import inspect_input, prepare_input
from fusioncore.build import BuildError
from tests.test_build import module

TID='040091C0232EE000'

def compress(data):
    try:
        import zstandard
        return zstandard.ZstdCompressor().compress(data)
    except ImportError:
        if not sys.platform.startswith('linux'):raise unittest.SkipTest('zstandard is unavailable')
        try:lib=c.CDLL('libzstd.so.1')
        except OSError:raise unittest.SkipTest('libzstd is unavailable')
        lib.ZSTD_compressBound.argtypes=[c.c_size_t];lib.ZSTD_compressBound.restype=c.c_size_t
        lib.ZSTD_compress.argtypes=[c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t,c.c_int];lib.ZSTD_compress.restype=c.c_size_t
        dst=c.create_string_buffer(lib.ZSTD_compressBound(len(data)));n=lib.ZSTD_compress(dst,len(dst),data,len(data),3)
        if n>len(dst):raise AssertionError('compression error')
        return dst.raw[:n]

def fixture(path,*,compressed=False,bad=False,title=TID,placeholder=True,duplicate=False,rom=True):
    npdm=bytearray(0x98);npdm[:4]=b'META';struct.pack_into('<II',npdm,0x70,0x80,24);npdm[0x80:0x84]=b'ACI0';struct.pack_into('<Q',npdm,0x90,int(title,16))
    data=[(b'main',module()[0]),(b'main.npdm',bytes(npdm)),(b'sdk',module()[0])]
    if duplicate:data.append((b'main.nso',module()[0]))
    pool=bytearray()
    def name(n):o=len(pool);pool.extend(n);return o,len(n)
    # Directories: package root, exefs, romfs. Root lists exefs and romfs;
    # the synthetic placeholder base does not contain any code.
    dirs=DIR.pack(*name(b''),0,2,0)+DIR.pack(*name(b'exefs'),2,len(data),0)+DIR.pack(*name(b'romfs'),2+len(data),0,0)
    entries=[(*name(n),raw,compress(raw) if compressed else raw) for n,raw in data]
    slots=struct.pack('<'+'I'*(2+len(data)),1,2,*range(3,3+len(data)))
    p=PKG.pack(0 if placeholder else int(title,16),0,NONE if placeholder else 1,NONE if placeholder or not rom else 2,0,0,0,0,0,0,0)+PKG.pack(int(title,16)+0x800,0,1,2 if rom else NONE,262144,1,0,0,0,0,0)
    start=TOC.size+len(p)+len(dirs)+len(entries)*FILE.size+len(slots)
    sz=start+len(pool);blob=(SUPER.size+sz+15)//16*16
    payload=bytearray();files=b''
    for j,(o,n,raw,encoded) in enumerate(entries):
        offset=blob+len(payload);digest=hashlib.sha256(raw).digest()
        if bad and j==0:digest=b'\0'*32
        files+=FILE.pack(o,n,len(raw),offset,len(encoded),digest,int(compressed),0,0)
        payload.extend(encoded);payload.extend(b'\0'*(-len(payload)%16))
    toc=TOC.pack(b'TOC\x01',2,3,len(entries),start,len(pool),0)+p+dirs+files+slots+pool
    head=SUPER.pack(b'NUP\x01',SUPER.size,0,SUPER.size,len(toc),hashlib.sha256(toc).digest(),blob,blob+len(payload),2,0,b'\0'*16,b'\0'*32)
    path.write_bytes(head+toc+b'\0'*(blob-len(head)-len(toc))+payload)
    return path

class NupTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.p=self.root/'game.nup'
    def test_prepare_switch2(self):
        fixture(self.p);report,root=inspect_input(self.p,TID,'v262144');self.assertIsNone(root);self.assertTrue(report['identity_verified']);self.assertTrue(report['exefs_hashes_verified']);self.assertFalse(report['romfs_verified']);self.assertFalse(report['game_ipa_supported'])
        job=prepare_input(self.p,TID,'v262144',self.root/'out',lambda _:None)
        self.assertEqual((job/'main/image.bin').read_bytes(),module()[1]);self.assertFalse(json.loads((job/'build-report.json').read_text())['native_ipa']);self.assertEqual(list((self.root/'out').glob('nxfusion-exefs-*')),[])
    def test_compressed(self):
        fixture(self.p,compressed=True);job=prepare_input(self.p,TID,'v262144',self.root/'out',lambda _:None);self.assertEqual((job/'sdk/image.bin').read_bytes(),module()[1])
    def test_switch1_base(self):
        tid='0100000000010000';fixture(self.p,title=tid,placeholder=False);r,_=inspect_input(self.p,tid,'v0');self.assertEqual(r['platform'],'Switch');self.assertTrue(r['identity_verified'])
    def test_payload_hash(self):
        fixture(self.p,bad=True)
        with self.assertRaisesRegex(BuildError,'SHA-256'):inspect_input(self.p,TID,'v262144')
    def test_missing_update(self):
        fixture(self.p)
        with self.assertRaisesRegex(BuildError,'absent'):inspect_input(self.p,TID,'v65536')
    def test_wrong_identity(self):
        fixture(self.p,title='0100000000010000')
        with self.assertRaisesRegex(BuildError,'program ID'):inspect_input(self.p,TID,'v262144')
    def test_duplicate_module(self):
        fixture(self.p,duplicate=True)
        with self.assertRaisesRegex(BuildError,'duplicate'):inspect_input(self.p,TID,'v262144')
    def test_missing_romfs(self):
        fixture(self.p,rom=False)
        report,_=inspect_input(self.p,TID,'v262144');self.assertFalse(report['romfs_declared']);self.assertTrue(report['exefs_hashes_verified']);self.assertIn('BUILD BLOCKED',str(report['warnings']))
        with Nup(self.p) as nup:
            with self.assertRaisesRegex(BuildError,'RomFS'):nup.require_game_data('v262144')
    def test_truncated(self):
        fixture(self.p);self.p.write_bytes(self.p.read_bytes()[:-1])
        with self.assertRaisesRegex(BuildError,'length'):inspect_input(self.p,TID,'v262144')
    def test_folder(self):
        fixture(self.p);r,_=inspect_input(self.root,TID,'v262144');self.assertTrue(r['identity_verified']);fixture(self.root/'second.nup')
        with self.assertRaisesRegex(BuildError,'multiple'):inspect_input(self.root,TID,'v262144')
    def test_zstd_wrong_size_and_trailing(self):
        raw=compress(b'abc')
        for src,size in [(raw,2),(raw+b'junk',3)]:
            with self.assertRaises(BuildError):zstd_decode(src,size)
