import tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
from fusioncore import windows_preflight as p
from fusioncore.build import BuildError

class PreflightTests(unittest.TestCase):
    def test_stages(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);tools={'clang':'clang','linker':'ld64.lld','metal':'metal','metallib':'metallib','sdk':str(root),'sdk_version':'27.1','deployment':'26.0','metal_target':'18.0'}
            def runner(args,*rest):
                out=Path(args[args.index('-o')+1]);name=args[0]
                if name=='clang':out.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,1,0,0,0,0))
                elif name=='ld64.lld':
                    c=struct.pack('<6I',0x32,24,2,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0)
                    out.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(c),0,0)+c)
                else:out.write_bytes(b'MTLBfixture' if name=='metallib' else b'AIRfixture')
                return ''
            with patch('fusioncore.windows_build.status'),patch.object(p,'discover',return_value=tools),patch.object(p,'command',side_effect=runner):
                job,report=p.preflight(root,root,log=lambda _:None);self.assertEqual(report['status'],'toolchain_preflight_passed');self.assertEqual(len(report['stages']),5);self.assertEqual(report['fusion_astc_shader']['status'],'compiled');self.assertFalse(report['device_verified']);self.assertTrue((job/'preflight.json').exists())

            def reject_fusion(args,*rest):
                if any(str(v).endswith('astc_fast.metal') for v in args):raise BuildError('shader rejected')
                return runner(args,*rest)
            with patch('fusioncore.windows_build.status'),patch.object(p,'discover',return_value=tools),patch.object(p,'command',side_effect=reject_fusion):
                job,report=p.preflight(root,root,log=lambda _:None);self.assertEqual(report['status'],'toolchain_preflight_passed');self.assertEqual(report['fusion_astc_shader']['status'],'failed');self.assertFalse(report['fusion_astc_shader']['gpu_execution_verified'])
    def test_discovery_failure(self):
        with tempfile.TemporaryDirectory() as d,patch('fusioncore.windows_build.status'),patch.object(p,'discover',side_effect=BuildError('missing SDK')),patch.object(p,'command') as command:
            job,report=p.preflight(d,d,log=lambda _:None);self.assertEqual(report['stages'],{'discover':'failed'});command.assert_not_called()
