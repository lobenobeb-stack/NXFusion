"""Check the compiled application after packaging, including iOS locale overrides."""
import plistlib
import sys
from pathlib import Path

from prepare import NETWORK, NEW


def check_identity(app: Path) -> None:
    def require(valid, label):
        if not valid:
            raise ValueError('NXFusion identity check failed for '+label)

    def check_names(info, label):
        for field in ('CFBundleDisplayName', 'CFBundleName'):
            require(info.get(field) == 'NXFusion', f'{label} {field}')

    info = plistlib.loads((app/'Info.plist').read_bytes())
    require(info['CFBundleIdentifier'] == NEW, 'mobile identifier')
    check_names(info, 'Info.plist')
    launch = info['UILaunchScreen']
    require(launch.get('UIImageName') == 'FusionMark' and
            launch.get('UIColorName') == 'FusionGround', 'launch screen')
    require(info['CFBundleIcons']['CFBundlePrimaryIcon']['CFBundleIconName'] == 'AppIcon', 'app icon')
    require(any(app.glob('AppIcon*.png')) and (app/'Assets.car').stat().st_size > 0, 'compiled assets')
    require('Absenti' in (app/'iBuilder-LICENSE.txt').read_text(), 'MIT attribution')
    for locale, message in NETWORK.items():
        directory = app/(locale+'.lproj')
        labels = plistlib.loads((directory/'InfoPlist.strings').read_bytes())
        check_names(labels, locale)
        require(labels['NSLocalNetworkUsageDescription'] == message, locale+' network consent')
        messages = plistlib.loads((directory/'Localizable.strings').read_bytes())
        text = ' '.join([*messages, *messages.values(), *labels.values()])
        require(all(old not in text for old in ('iBuilderNX', 'NXBuilder')) and any('NXFusion' in s for s in messages.values()), locale+' translations')


if __name__ == '__main__':
    check_identity(Path(sys.argv[1]))
    print('NXFusion mobile identity verified in compiled IPA for '+', '.join(NETWORK))
