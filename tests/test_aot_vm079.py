import os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region

RET=0xd65f03c0
def region(*w):return struct.pack('<'+'I'*len(w),*w)
def mov(r,v):return 0xd2800000|(v<<5)|r
def access(size,opc,rn,rt,off=0):return 0x39000000|(size<<30)|(opc<<22)|(off<<10)|(rn<<5)|rt

class VmSourceTests(unittest.TestCase):
    def test_default_and_opt_in(self):
        self.assertFalse(translate_region(region(RET)).startswith('#define FUSION_GUEST_BYTES 65536'))
        self.assertTrue(translate_region(region(RET),paged_memory=True).startswith('#define FUSION_GUEST_BYTES 65536'))
    def test_guest_event_dispatch_checked(self):
        self.assertIn('s.kernel_call(24)',translate_region(region(0xd4000301,RET),kernel=True,paged_memory=True))

class VmExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name=='nt':raise unittest.SkipTest('Native CMake tests run on Windows; translated execution runs on Mac/Linux CI.')
        cls.compiler=shutil.which('clang++') or shutil.which('g++')
        if not cls.compiler:raise unittest.SkipTest('C++ compiler unavailable')
    def execute(self,words,status,value=None,*,paged=True,kernel=False,arg=123):
        source=translate_region(region(*words),paged_memory=paged,kernel=kernel)
        expect='' if value is None else f'&&out==UINT64_C({value})'
        source+=f'\nint main(){{uint64_t out=0;return (fusion_run(UINT64_C({arg}),100,&out)=={status}{expect})?0:1;}}\n'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'vm.cpp').write_text(source,encoding='utf-8')
            subprocess.run([self.compiler,'-std=c++17','-Wall','-Wextra','-Werror',str(p/'vm.cpp'),'-o',str(p/'vm')],capture_output=True,text=True,check=True,timeout=60)
            subprocess.run([str(p/'vm')],check=True,timeout=5)
    def test_default_unchanged(self):
        self.execute([mov(1,0),access(3,0,1,0),access(3,1,1,0),RET],0,123,paged=False)
        self.execute([mov(1,8192),access(3,0,1,0),RET],2,paged=False)
    def test_guard_pages(self):
        for at in (0,32768):
            with self.subTest(at=at):self.execute([mov(1,at),access(0,1,1,0),RET],2)
    def test_read_only_page(self):
        self.execute([mov(1,4096),access(3,1,1,0),RET],0,0)
        self.execute([mov(1,4096),access(0,0,1,0),RET],2)
    def test_rw_roundtrip(self):self.execute([mov(1,8192),access(3,0,1,0),access(3,1,1,0),RET],0,123)
    def test_cross_page_fault(self):self.execute([mov(1,32764),access(3,0,1,0),RET],2)
    def test_stack(self):self.execute([0xd10043ff,access(3,0,31,0),access(3,1,31,0),0x910043ff,RET],0,123)
    def test_pair_rejects_cross_page(self):
        # STP x0,x2,[x1] crosses from writable into unmapped page.
        self.execute([mov(1,32760),0xa9000820,RET],2)
    def test_kernel_pointer_guard(self):
        self.execute([mov(1,0),mov(2,1),mov(3,0),0xd4000301,RET],0,0xe601,kernel=True)

if __name__=='__main__':unittest.main()
