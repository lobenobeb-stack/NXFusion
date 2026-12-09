"""Update original Orion native setup packaging, preserving upstream credits and build logic."""
import argparse
import ast
from pathlib import Path

VERSION='0.37.8'
OLD='0.37.3'


def exact(s,old,new):
    if s.count(old)!=1: raise ValueError(f'Expected one anchor: {old!r}')
    return s.replace(old,new,1)


def update_ui_version(s):
    s=exact(s,"version = QLabel('NXFusion 0.37.3 Beta')", "version = QLabel('NXFusion 0.37.8 Beta')")
    s=exact(s,"'NXFusion v0.37.3 Beta · Orion'", "'NXFusion v0.37.8 Beta · Orion'")
    ast.parse(s)
    return s


def add_payload(s):
    return exact(s,"'install_nxfusion.py', 'orion_layout.py',", "'install_nxfusion.py', 'orion_layout.py', 'fusion_room.py',")


def windows(s):
    s=add_payload(s)
    s=exact(s,"'Orion-0.37.3'","'Orion-0.37.8'")
    s=exact(s,"assert sys.version_info[:2] == (3,12)","assert sys.version_info[:2] == (3,12) and sys.version_info.releaselevel == \"final\"")
    ast.parse(s)
    return s


def mac(s):
    s=add_payload(s)
    s=exact(s,"'CFBundleShortVersionString': '0.37.3'", "'CFBundleShortVersionString': '0.37.8'")
    s=exact(s,"'CFBundleVersion': '0.37.3'", "'CFBundleVersion': '0.37.8'")
    s=exact(s,"NXFusion-Orion-0.37.3-macOS-arm64.dmg", "NXFusion-Orion-0.37.8-macOS-arm64.dmg")
    ast.parse(s)
    return s


def mac_launcher(s):
    s=exact(s,'Orion-0.37.3','Orion-0.37.8')
    return exact(s,"'install_nxfusion.py' 'orion_layout.py'", "'install_nxfusion.py' 'orion_layout.py' 'fusion_room.py'")


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);a=p.parse_args()
    paths=[('release/windows_setup.py',windows),('release/package_macos.py',mac),('release/macos_launcher.sh',mac_launcher)]
    results=[]
    for name,fn in paths:
        path=a.source/name
        if path.is_symlink():raise ValueError('Refusing symbolic link: '+name)
        results.append((path,fn(path.read_text(encoding='utf-8'))))
    for path,data in results:path.write_text(data,encoding='utf-8',newline='\n')
    print('Prepared original Windows and macOS setup packaging for v0.37.8. Native packaging still required.')

if __name__=='__main__':main()
