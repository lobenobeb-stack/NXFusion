"""Build native x64 and ARM64 launchers with LLVM, using generated Win32 import libs and icon resources.
No SDK or binary redistributables needed. Source is included for reproducibility.
"""
import argparse,os,shutil,struct,subprocess,tempfile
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

def build(root,out,installer=None,clang='clang++',linker='lld-link',arch='x64'):
    target = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch]
    def tool(name):
        found = shutil.which(name)
        if not found and os.name == 'nt':
            for env in ('ProgramFiles', 'ProgramW6432'):
                if os.environ.get(env):
                    found = shutil.which(name, path=str(Path(os.environ[env])/'LLVM/bin'))
                    if found: break
        if not found:
            raise FileNotFoundError(f'Install LLVM with Clang and LLD. Missing {name}')
        return found
    clang, linker = tool(clang), tool(linker)
    root=Path(root).resolve();out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    libs={'kernel32':['GetModuleFileNameW','GetSystemDirectoryW','GetFileAttributesW','ExitProcess','FindResourceW','LoadResource','SizeofResource','LockResource','GetTempPathW','GetTempFileNameW','CreateFileW','WriteFile','CloseHandle','DeleteFileW','SetEnvironmentVariableW','CreateProcessW','WaitForSingleObject','GetExitCodeProcess'],'shell32':['ShellExecuteW'],'user32':['MessageBoxW']}
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);libpaths=[]
        for dll,exports in libs.items():
            f=d/(dll+'.def');f.write_text('LIBRARY '+dll+'.dll\nEXPORTS\n'+'\n'.join(exports)+'\n');lib=d/(dll+'.lib');run([linker,'/lib','/def:'+str(f),'/machine:'+arch,'/out:'+str(lib)]);libpaths.append(lib)
        src=root/'windows-launcher'/('installer.cpp' if installer else 'launcher.cpp');obj=d/'launcher.obj';resource=d/'icon.res';resource.write_bytes(res(root/'assets/nxfusion.ico',installer))
        run([clang,'--target='+target+'-pc-windows-msvc','-O2','-ffreestanding','-fno-exceptions','-fno-rtti','-fno-stack-protector','-c',src,'-o',obj]);run([linker,'/entry:entry','/subsystem:windows','/machine:'+arch,'/nodefaultlib','/dynamicbase','/nxcompat','/out:'+str(out),obj,resource,*libpaths]);return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--payload');p.add_argument('--arch',choices=['x64','arm64'],default='x64');a=p.parse_args();build(Path(__file__).resolve().parents[1],a.out,a.payload,arch=a.arch)
