"""Stage only engine inputs from the matching, digest-pinned iBuilder release."""
import argparse
import hashlib
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import zipfile

from prepare import PINS, check_pins

PREFIX = 'Payload/HyperCore.app/'
BRIDGE = 'Frameworks/RyujinxShaderBridge.framework/'
RELEASE = 'https://github.com/Absenti/iBuilder/releases/download/v0.2.6/iBuilder-0.2.6.ipa'
CHAIN = ('https://raw.githubusercontent.com/seedds/nxnative/' +
         PINS['mobile_nxnative'] + '/dm/gfx/nvn/dmsh_chain.h')


def checked(path, expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError('Dependency SHA-256 mismatch for ' + path.name)


def unpack(ipa, header, stage):
    checked(ipa, PINS['ibuilder_release_sha256'])
    checked(header, PINS['mobile_chain_header_sha256'])
    chain = PINS['mobile_chain']
    if f'#define DMSH_CHAIN "{chain}"' not in header.read_text():
        raise ValueError('Shader header mismatch')
    with zipfile.ZipFile(ipa) as z:
        metadata = plistlib.loads(z.read(PREFIX + 'HyperBuild.plist'))
        info = plistlib.loads(z.read(PREFIX + 'Info.plist'))
        if (info['CFBundleIdentifier'] != 'dev.ibuilder.app' or
                info['CFBundleShortVersionString'] != '0.2.6' or
                metadata['shader_chain'] != chain or metadata['rust_shader_chain'] != chain or
                metadata['engine'] != f"next (nxnative {PINS['mobile_nxnative'][:12]} + NX2Apple {PINS['mobile_nx2apple'][:8]})"):
            raise ValueError('Mismatched mobile engine or translator')
        host = z.read(PREFIX + 'host-prebuilt.dylib')
        # HyperBuild records the pre-signing digest. Pin the packaged bytes separately.
        if (metadata['host_sha256'] != PINS['mobile_build_host_sha256'] or
                hashlib.sha256(host).hexdigest() != PINS['mobile_host_sha256'] or
                b'\0' + chain.encode() + b'\0' not in host):
            raise ValueError('Mismatched mobile host')
        for member in z.infolist():
            if not member.filename.startswith(PREFIX) or member.is_dir():
                continue
            name = member.filename[len(PREFIX):]
            if name == 'host-prebuilt.dylib':
                dest = stage / 'dist/host-next/host-prebuilt-loadable-ios.dylib'
            elif name in (BRIDGE+'Info.plist', BRIDGE+'RyujinxShaderBridge'):
                dest = stage / 'dist/frameworks/device' / name.split('/', 1)[1]
            elif re.fullmatch(r'dm/(games|gfx|host|font)/[\w./-]+', name) and '..' not in name:
                dest = stage / 'target/engine-inputs/engine' / name
            else:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(member) as source, dest.open('xb') as output:
                shutil.copyfileobj(source, output)
            if dest.name == 'RyujinxShaderBridge':
                dest.chmod(0o755)
    dm = stage / 'target/engine-inputs/engine/dm'
    if (len(list(dm.glob('games/*/game.tsv'))) != 677 or
            not (dm / 'font/LICENSE-FONTS.txt').is_file() or
            not (dm / 'font/standard.ttf').is_file() or
            'DM_NET_ONLINE' not in (dm / 'host/hle_net_backend.c').read_text()):
        raise ValueError('Incomplete engine tables, networking or fonts')
    checked(stage / 'dist/frameworks/device/RyujinxShaderBridge.framework/RyujinxShaderBridge',
            PINS['mobile_bridge_sha256'])
    shutil.copyfile(header, dm / 'gfx/nvn/dmsh_chain.h')


def install(root, ipa=None, header=None):
    check_pins(root)
    folders = ('target/engine-inputs', 'dist/host-next', 'dist/frameworks/device/RyujinxShaderBridge.framework')
    if any((root / f).exists() for f in folders):
        raise FileExistsError('Use a freshly prepared mobile source tree')
    with tempfile.TemporaryDirectory(dir=root) as work:
        stage = Path(work)
        def fetch(url, name):
            path = stage / name
            subprocess.run(['curl', '-fsSL', '--proto', '=https', '--retry', '2',
                            '--max-time', '300', '-o', path, url], check=True)
            return path
        unpack(ipa or fetch(RELEASE, 'ibuilder.ipa'), header or fetch(CHAIN, 'chain.h'), stage)
        (stage / 'dist/host-next/.nxfusion-release').touch()
        for folder in folders:
            (root / folder).parent.mkdir(parents=True, exist_ok=True)
            (stage / folder).rename(root / folder)
    print('Verified iBuilder 0.2.6 release inputs, 677 game tables and shader chain', PINS['mobile_chain'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--ipa', type=Path)
    parser.add_argument('--header', type=Path)
    args = parser.parse_args()
    install(args.root.resolve(), args.ipa, args.header)
