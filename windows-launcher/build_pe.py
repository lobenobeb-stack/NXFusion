"""Build native x64 launchers with LLVM, using generated Win32 import libs and icon resources.
No SDK or binary redistributables needed. Source is included for reproducibility.
"""
import runpy
import argparse,struct,subprocess,tempfile
from pathlib import Path

def record(typ,ident,data):
    # Resource header with ordinal type/name, DWORD padding, language and flags.
    hdr=struct.pack('<IIHHHHIHHII',len(data),32,0xffff,typ,0xffff,ident,0,0x1030,0x409,0,0)
    return hdr+data+b'\0'*(-len(data)%4)

def res(icon,payload=None):
    raw=Path(icon).read_bytes();reserved,typ,n=struct.unpack_from('<HHH',raw)
    assert (reserved,typ)==(0,1) and n>0
    output=struct.pack('<IIHHHHIHHII',0,32,0xffff,0,0xffff,0,0,0,0,0,0);group=raw[:6]
    for i in range(n):
        w,h,c,r,planes,bpp,size,off=struct.unpack_from('<BBBBHHII',raw,6+16*i)
        data=raw[off:off+size];assert len(data)==size
        output+=record(3,i+1,data);group+=struct.pack('<BBBBHHIH',w,h,c,r,planes,bpp,size,i+1)
    output+=record(14,1,group)
    if payload is not None:output+=record(10,101,Path(payload).read_bytes())
    return output

def run(args):subprocess.run([str(x) for x in args],check=True)

def build(root,out,installer=None,clang='clang++',linker='lld-link'):
    root=Path(root).resolve();out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    libs={'kernel32':['GetModuleFileNameW','GetEnvironmentVariableW','GetSystemDirectoryW','GetFileAttributesW','ExitProcess','FindResourceW','LoadResource','SizeofResource','LockResource','GetTempPathW','GetTempFileNameW','CreateFileW','WriteFile','CloseHandle','DeleteFileW','SetEnvironmentVariableW','CreateProcessW','WaitForSingleObject','GetExitCodeProcess'],'shell32':['ShellExecuteW'],'user32':['MessageBoxW']}
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);libpaths=[]
        for dll,exports in libs.items():
            f=d/(dll+'.def');f.write_text('LIBRARY '+dll+'.dll\nEXPORTS\n'+'\n'.join(exports)+'\n');lib=d/(dll+'.lib');run([linker,'/lib','/def:'+str(f),'/machine:x64','/out:'+str(lib)]);libpaths.append(lib)
        src=root/'windows-launcher'/('installer.cpp' if installer else 'launcher.cpp');obj=d/'launcher.obj';resource=d/'icon.res';resource.write_bytes(res(root/'assets/nxfusion.ico',installer))
        version=runpy.run_path(str(root/'fusioncore/release.py'))['VERSION']
        run([clang,f'-DNXFUSION_VERSION=L"{version}"','--target=x86_64-pc-windows-msvc','-O2','-ffreestanding','-fno-exceptions','-fno-rtti','-fno-stack-protector','-c',src,'-o',obj]);run([linker,'/entry:entry','/subsystem:windows','/machine:x64','/nodefaultlib','/dynamicbase','/nxcompat','/out:'+str(out),obj,resource,*libpaths]);return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--payload');a=p.parse_args();build(Path(__file__).resolve().parents[1],a.out,a.payload)
