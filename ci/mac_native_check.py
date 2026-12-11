"""Build an ORIGINAL iOS test IPA with the real Apple SDK; no games or keys."""
import argparse, platform, subprocess, sys
from pathlib import Path
from fusioncore.iosbuild import build_smoke

def xcrun(*args):return subprocess.check_output(['xcrun','--sdk','iphoneos',*args],text=True).strip()
def main(out):
    if sys.platform!='darwin' or platform.machine()!='arm64':raise RuntimeError('Apple Silicon runner required')
    job=build_smoke(xcrun('--find','clang'),xcrun('--find','ld'),xcrun('--show-sdk-path'),Path(out))
    print('Original iOS diagnostic IPA:',job/'FusionSmoke.ipa')
    return job

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='dist/mac-smoke');a=p.parse_args();main(a.out)
