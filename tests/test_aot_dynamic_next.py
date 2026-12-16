import hashlib, struct, unittest
from fusioncore.aot_dynamic_next import discover, link_dynamic, DYN, SYM
from fusioncore.aot_image import parse_nso
from fusioncore.aot_reloc import RELA, JUMP_SLOT, RELATIVE
from fusioncore.a64 import TranslationError

def fixture(provider=False, *, bad=None):
    text=struct.pack('<III',0xd503201f,4096,0xd65f03c0)
    ro=bytearray(512);ro[:4]=b'MOD0';struct.pack_into('<i',ro,4,256)
    strings=b'\0increment\0';ro[64:64+len(strings)]=strings
    SYM.pack_into(ro,128+24,1,0x12,0,1 if provider else 0,8 if provider else 0,4 if provider else 0)
    records=b'' if provider else RELA.pack(8192,(1<<32)|JUMP_SLOT,0)
    ro[224:224+len(records)]=records
    tags=[(5,4096+64),(10,len(strings)),(6,4096+128),(11,24),(7,4096+224),(8,len(records)),(9,24),(0,0)]
    if bad=='function_data':SYM.pack_into(ro,152,1,0x12,0,1,8192,4)
    if bad=='function_unaligned':SYM.pack_into(ro,152,1,0x12,0,1,1,4)
    if bad=='tag':tags[0]=(17,0)
    if bad=='size':tags[5]=(8,25)
    if bad=='index':RELA.pack_into(ro,224,8192,(2<<32)|JUMP_SLOT,0)
    if bad=='binding':ro[128+24+4]=0x22
    if bad=='mod0':ro[0]=0
    if bad=='name':struct.pack_into('<I',ro,152,999)
    if bad=='duplicate':tags[1]=tags[0]
    if bad=='crosscheck':tags[0]=(5,4096+65)
    for i,(k,v) in enumerate(tags):DYN.pack_into(ro,256+i*16,k,v)
    h=bytearray(256);h[:4]=b'NSO0';struct.pack_into('<I',h,12,0x38);struct.pack_into('<I',h,0x3c,8)
    struct.pack_into('<IIII',h,0x90,64,len(strings),128,48)
    body=bytearray()
    for j,raw in enumerate((text,bytes(ro),bytes(8))):
        struct.pack_into('<III',h,0x10+16*j,256+len(body),4096*j,len(raw));struct.pack_into('<I',h,0x60+4*j,len(raw));h[0xa0+32*j:0xc0+32*j]=hashlib.sha256(raw).digest();body.extend(raw)
    return bytes(h+body)

class DynamicTests(unittest.TestCase):
    def test_function_must_name_code(self):
        for bad in ('function_data','function_unaligned'):
            with self.subTest(bad=bad), self.assertRaisesRegex(TranslationError,'module text'):
                discover('sdk',fixture(True,bad=bad))

    def test_discover_import(self):
        m=discover('main',fixture());self.assertEqual(m.imports,{1:'increment'});self.assertEqual(m.exports,{})
    def test_discover_export(self):
        m=discover('sdk',fixture(True));self.assertEqual(m.exports,{'increment':8});self.assertEqual(m.imports,{})
    def test_link(self):
        result=link_dynamic([('main',fixture()),('sdk',fixture(True))]);self.assertEqual(dict(result.symbols),{'increment':16392});self.assertEqual(struct.unpack_from('<Q',result.images[0].segments[2].data)[0],16392)
    def test_unresolved(self):
        with self.assertRaises(TranslationError):link_dynamic([('main',fixture())])
    def test_default_loader_stays_strict(self):
        with self.assertRaises(TranslationError):parse_nso(fixture())
    def test_invalid_metadata(self):
        for bad in ('tag','size','index','binding','mod0','name','duplicate','crosscheck'):
            with self.subTest(bad=bad),self.assertRaises(TranslationError):discover('main',fixture(bad=bad))
    def test_bad_hash(self):
        r=bytearray(fixture());r[-1]^=1
        with self.assertRaises(TranslationError):discover('main',bytes(r))
    def test_bad_header_extent(self):
        r=bytearray(fixture());struct.pack_into('<I',r,0x98,0xffffffff)
        with self.assertRaises(TranslationError):discover('main',bytes(r))
    def test_duplicate_exports(self):
        with self.assertRaises(TranslationError):link_dynamic([('a',fixture(True)),('b',fixture(True))])
    def test_input_unchanged(self):
        raw=fixture();copy=bytes(raw);discover('main',raw);self.assertEqual(raw,copy)
if __name__=='__main__':unittest.main()
