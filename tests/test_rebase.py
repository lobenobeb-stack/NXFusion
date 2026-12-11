import struct, unittest, tempfile, os, shutil
from pathlib import Path
from fusioncore.reloc import rebase_relative, RelocError
from fusioncore.iosbuild import tool_path, run_cmd
from fusioncore.build import BuildError

SEG=[{'name':'text','virtual_offset':0,'size':4096},{'name':'rodata','virtual_offset':4096,'size':4096},{'name':'data','virtual_offset':8192,'size':4096}]
BASE=0x100000000

def fixture():
    b=bytearray(12288)
    struct.pack_into('<I',b,4,0x20);b[0x20:0x24]=b'MOD0';struct.pack_into('<i',b,0x24,0x20)
    tags=[(7,0x1100),(8,24),(9,24),(35,16),(36,0x1200),(37,8),(0,0)]
    for i,t in enumerate(tags):struct.pack_into('<qQ',b,0x40+16*i,*t)
    struct.pack_into('<QQq',b,0x1100,0x2000,1027,0x1234)
    struct.pack_into('<QQ',b,0x1200,0x2008,0b1011)
    for off,a in [(0x2008,0x100),(0x2010,0x200),(0x2020,0x300)]:struct.pack_into('<Q',b,off,a)
    return b

class RebaseTests(unittest.TestCase):
    def test_relative_and_bitmap(self):
        b=fixture();before=bytes(b);out,r=rebase_relative(b,SEG,BASE)
        self.assertEqual(bytes(b),before);self.assertEqual(r['writes'],4);self.assertFalse(r['executed'])
        for off,a in [(0x2000,0x1234),(0x2008,0x100),(0x2010,0x200),(0x2020,0x300)]:self.assertEqual(struct.unpack_from('<Q',out,off)[0],BASE+a)
        self.assertEqual(out[:8192],before[:8192])
    def test_bss(self):
        b=fixture();struct.pack_into('<Q',b,0x1100,len(b));out,r=rebase_relative(b,SEG,BASE,8)
        self.assertEqual(len(out),len(b)+8);self.assertEqual(struct.unpack_from('<Q',out,len(b))[0],BASE+0x1234)
    def test_unsupported_is_atomic(self):
        b=fixture();struct.pack_into('<Q',b,0x1108,1032);before=bytes(b)
        with self.assertRaisesRegex(RelocError,'Unimplemented'):rebase_relative(b,SEG,BASE)
        self.assertEqual(bytes(b),before)
    def test_rodata_write(self):
        b=fixture();struct.pack_into('<Q',b,0x1100,0x1010)
        with self.assertRaisesRegex(RelocError,'outside data'):rebase_relative(b,SEG,BASE)
    def test_negative_addend(self):
        b=fixture();struct.pack_into('<q',b,0x1110,-1)
        with self.assertRaisesRegex(RelocError,'addend'):rebase_relative(b,SEG,BASE)
    def test_outside_addend(self):
        b=fixture();struct.pack_into('<q',b,0x1110,len(b))
        with self.assertRaisesRegex(RelocError,'addend'):rebase_relative(b,SEG,BASE)
    def test_base_alignment(self):
        with self.assertRaisesRegex(RelocError,'aligned'):rebase_relative(fixture(),SEG,BASE+1)
    def test_overflow(self):
        with self.assertRaisesRegex(RelocError,'budget'):rebase_relative(fixture(),SEG,2**64-4096)
    def test_overlap_metadata(self):
        b=fixture();struct.pack_into('<i',b,0x24,0x20e0);b[0x2100:0x2170]=b[0x40:0xb0];struct.pack_into('<Q',b,0x1100,0x2100)
        with self.assertRaisesRegex(RelocError,'overlaps metadata'):rebase_relative(b,SEG,BASE)
    def test_gap_addend(self):
        seg=[dict(s) for s in SEG];seg[0]['size']=0x800
        b=fixture();struct.pack_into('<q',b,0x1110,0x900)
        with self.assertRaisesRegex(RelocError,'addend'):rebase_relative(b,seg,BASE)

class ToolPathTests(unittest.TestCase):
    def test_preserve_driver(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'lld').touch()
            try:(p/'ld64.lld').symlink_to('lld')
            except (OSError,NotImplementedError):self.skipTest('symlinks unavailable')
            self.assertEqual(tool_path(p/'ld64.lld').name,'ld64.lld')
            self.assertNotEqual(tool_path(p/'ld64.lld'),(p/'ld64.lld').resolve())
    def test_error_context(self):
        import sys
        with self.assertRaisesRegex(BuildError,'fixture failure'):
            run_cmd([sys.executable,'-c','print("fixture failure");raise SystemExit(2)'],log=lambda s:None)
