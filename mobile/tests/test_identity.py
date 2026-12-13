import plistlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare
from verify_identity import check_identity


class Identity(unittest.TestCase):
    def test_icon_is_opaque_rgb(self):
        data = (prepare.HERE/'NXFusion.png').read_bytes()
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>IIBB',data[16:26]), (1024,1024,8,2))

    def test_compiled_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            def write(name, data):
                path = app/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(plistlib.dumps(data,fmt=plistlib.FMT_BINARY))
            names = dict(CFBundleName='NXFusion', CFBundleDisplayName='NXFusion')
            write('Info.plist',dict(names,CFBundleIdentifier=prepare.NEW,
                UILaunchScreen=dict(UIImageName='FusionMark',UIColorName='FusionGround'),
                CFBundleIcons=dict(CFBundlePrimaryIcon=dict(CFBundleIconName='AppIcon'))))
            (app/'iBuilder-LICENSE.txt').write_text('Copyright (c) 2026 Absenti')
            (app/'Assets.car').write_bytes(b'assets')
            (app/'AppIcon60x60@2x.png').write_bytes((prepare.HERE/'NXFusion.png').read_bytes())
            for locale, message in prepare.NETWORK.items():
                write(f'{locale}.lproj/InfoPlist.strings',dict(names,NSLocalNetworkUsageDescription=message))
                write(f'{locale}.lproj/Localizable.strings',{'NXFusion':'NXFusion'})
            check_identity(app)
            write('fr.lproj/Localizable.strings',{'NXFusion':'iBuilderNX'})
            with self.assertRaisesRegex(ValueError,'fr translations'):
                check_identity(app)
            write('fr.lproj/Localizable.strings',{'NXFusion':'NXFusion'})
            write('es.lproj/InfoPlist.strings',dict(names,CFBundleDisplayName='iBuilderNX'))
            with self.assertRaisesRegex(ValueError,'es CFBundleDisplayName'):
                check_identity(app)
