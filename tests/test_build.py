import hashlib, json, plistlib, struct, tempfile, unittest, zipfile
from pathlib import Path
import lz4.block
from fusioncore.build import prepare, validate_ipa, BuildError

def module(bad_hash=False):
    h=bytearray(256);h[:4]=b'NSO0';h[64:96]=b'\x01'*32
    flags=0x3f;struct.pack_into('<I',h,12,flags)
    raw=[b'a'*8192,b'SwitchVirtualAddressSpaceSize'+b'b'*4070,b'c'*4096]
    raw[1]=raw[1][:4096].ljust(4096,b'b')
    buf=bytearray(h)
    for i,r in enumerate(raw):
        z=lz4.block.compress(r,store_size=False)
        struct.pack_into('<III',buf,16+16*i,len(buf),[0,8192,12288][i],len(r))
        struct.pack_into('<I',buf,96+4*i,len(z));buf[160+32*i:192+32*i]=hashlib.sha256(r).digest();buf.extend(z)
    if bad_hash:buf[160]^=1
    return bytes(buf),b''.join(raw)

class BuildTests(unittest.TestCase):
    def test_preparation(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);e=p/'game'/'ExeFS';e.mkdir(parents=True);data,expected=module();(e/'main').write_bytes(data);(e/'sdk').write_bytes(data)
            job=prepare(e.parent,'040091C0232EE000','v262144',p/'output',lambda _:None)
            r=json.loads((job/'build-report.json').read_text());self.assertEqual(r['status'],'prepared_only');self.assertFalse(r['native_ipa']);self.assertEqual(set(r['modules']),{'main','sdk'});self.assertEqual((job/'main'/'image.bin').read_bytes(),expected);self.assertTrue(r['modules']['main']['ue_address_option_present']);self.assertTrue(all(x['header_hash_checked'] for x in r['modules']['main']['segments']))
    def test_bad_hash(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'main').write_bytes(module(True)[0]);out=p/'out'
            with self.assertRaisesRegex(BuildError,'SHA-256 mismatch'):prepare(p/'main','040091C0232EE000','v262144',out,lambda _:None)
            r=json.loads(next(out.glob('*/build-report.json')).read_text());self.assertEqual(r['status'],'failed')
    def test_container_refusal(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'test.nup').touch()
            with self.assertRaisesRegex(BuildError,'requires extracted'):prepare(p/'test.nup','040091C0232EE000','v262144',p/'out',lambda _:None)
    def test_ipa_platform(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'game.ipa'
            for platform in (2,7):
                with zipfile.ZipFile(p,'w') as z:
                    z.writestr('Payload/Game.app/Info.plist',plistlib.dumps({'CFBundleExecutable':'Game','CFBundleIdentifier':'test.game'}));z.writestr('Payload/Game.app/Game',struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,48,0,0)+struct.pack('<6I',0x32,24,platform,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0))
                if platform==2:self.assertEqual(validate_ipa(p)['bundle_id'],'test.game')
                else:
                    with self.assertRaises(BuildError):validate_ipa(p)
