"""Bounded independent reader of unencrypted NUP v1 ExeFS (not a game runtime).
Only selected executable files are read; ROMFS and DLC are not extracted.
Format: https://github.com/a55uka/nup/blob/meow/SPEC.md
"""
import hashlib, re, struct, sys
from pathlib import Path
from .build import BuildError
from .game_compat import SUPER, TOC, PKG

DIR=struct.Struct('<IIIIQ')
FILE=struct.Struct('<IIQQQ32sBBH12x')
NONE=0xffffffff
MAX_TOC=128*1024*1024
MAX_MODULE=128*1024*1024
MAX_TOTAL=512*1024*1024
MODULE=re.compile(rb'(?:main|sdk|rtld|subsdk[0-9]+)(?:\.nso)?')

def exact(f,n):
    data=f.read(n)
    if len(data)!=n:raise BuildError('Truncated NUP data')
    return data

def zstd_decode(raw,size):
    # Windows uses the installed zstandard wheel. On Linux the system libzstd
    # offers the same bounded single-frame decode without a Python dependency.
    try:import zstandard as z
    except ImportError:
        if not sys.platform.startswith('linux'):raise BuildError('Install zstandard: py -3.12 -m pip install zstandard') from None
        import ctypes as c
        try:lib=c.CDLL('libzstd.so.1')
        except OSError:raise BuildError('Install the zstandard Python package') from None
        lib.ZSTD_findFrameCompressedSize.argtypes=[c.c_void_p,c.c_size_t];lib.ZSTD_findFrameCompressedSize.restype=c.c_size_t
        lib.ZSTD_decompress.argtypes=[c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t];lib.ZSTD_decompress.restype=c.c_size_t
        lib.ZSTD_isError.argtypes=[c.c_size_t];lib.ZSTD_isError.restype=c.c_uint
        if lib.ZSTD_findFrameCompressedSize(raw,len(raw))!=len(raw):raise BuildError('Invalid or trailing Zstandard frame')
        dst=c.create_string_buffer(size);n=lib.ZSTD_decompress(dst,size,raw,len(raw))
        if lib.ZSTD_isError(n) or n!=size:raise BuildError('Zstandard decoded size mismatch')
        return dst.raw
    try:
        params=z.get_frame_parameters(raw)
        if params.content_size not in (size,z.CONTENTSIZE_UNKNOWN) or params.window_size>MAX_MODULE:raise BuildError('Zstandard frame exceeds declared size or window budget')
        result=z.ZstdDecompressor(max_window_size=MAX_MODULE//1024).decompress(raw,max_output_size=size,allow_extra_data=False)
    except z.ZstdError as e:raise BuildError('Zstandard decoding failed: '+str(e)) from e
    if len(result)!=size:raise BuildError('Zstandard decoded size mismatch')
    return result

def program_id(raw):
    if len(raw)<0x80 or raw[:4]!=b'META':raise BuildError('Invalid NUP NPDM header')
    off,n=struct.unpack_from('<II',raw,0x70)
    if off<0x80 or n<24 or off+n>len(raw) or raw[off:off+4]!=b'ACI0':raise BuildError('Invalid NUP NPDM ACI0 bounds')
    return f'{struct.unpack_from("<Q",raw,off+16)[0]:016X}'

class Nup:
    def __init__(self,path):
        self.path=Path(path);self.f=self.path.open('rb')
        try:self._load()
        except BaseException:self.f.close();raise
    def __enter__(self):return self
    def __exit__(self,*args):self.f.close()
    def _load(self):
        f=self.f
        magic,hsize,_,off,size,digest,blob,length,count,flags,_,_=SUPER.unpack(exact(f,SUPER.size))
        f.seek(0,2)
        if magic!=b'NUP\x01' or hsize<SUPER.size or off!=hsize or flags or length!=f.tell() or not count or not TOC.size<=size<=MAX_TOC or off+size>blob or blob>length or blob%16:raise BuildError('Invalid NUP header, length or metadata budget')
        f.seek(off);self.toc=exact(f,size)
        if hashlib.sha256(self.toc).digest()!=digest:raise BuildError('NUP TOC checksum mismatch')
        magic,n,self.nd,self.nf,self.pool,plen,_=TOC.unpack_from(self.toc)
        self.doff=TOC.size+n*PKG.size;self.foff=self.doff+self.nd*DIR.size;self.soff=self.foff+self.nf*FILE.size
        if magic!=b'TOC\x01' or n!=count or not self.nd or self.soff>self.pool or self.pool+plen>size or (self.pool-self.soff)%4:raise BuildError('Malformed NUP table')
        self.plen=plen;self.nslots=(self.pool-self.soff)//4;self.blob=blob;self.length=length
        self.packages={}
        for i in range(n):
            tid,root,exe,rom,ver,kind,pflags,r1,r2,meta,ms=PKG.unpack_from(self.toc,TOC.size+i*PKG.size)
            if kind>4 or pflags&~1 or r1 or r2 or root>=self.nd or any(d!=NONE and d>=self.nd for d in (exe,rom)) or (ms and meta+ms>length):raise BuildError('Invalid NUP package record')
            if kind in (0,1):
                k='v'+str(ver if kind else 0)
                if (kind==1 and not ver) or k in self.packages:raise BuildError('Duplicate or invalid NUP version')
                self.packages[k]=(exe,rom)
        if 'v0' not in self.packages:raise BuildError('NUP base package missing')
    def name(self,off,n):
        if off+n>self.plen:raise BuildError('NUP name out of bounds')
        return self.toc[self.pool+off:self.pool+off+n]
    def file(self,i):
        if not 0<=i<self.nf:raise BuildError('NUP file index out of bounds')
        o,n,size,off,stored,digest,codec,flags,_=FILE.unpack_from(self.toc,self.foff+i*FILE.size)
        if codec not in (0,1) or flags or (size and (off<self.blob or off%16 or not stored or off+stored>self.length or (codec==0 and size!=stored))) or (not size and (off or stored or codec)):raise BuildError('Invalid NUP file extent or codec')
        return self.name(o,n),size,off,stored,digest,codec
    def children(self,d):
        if not 0<=d<self.nd:raise BuildError('NUP ExeFS directory missing')
        _,_,first,n,_=DIR.unpack_from(self.toc,self.doff+d*DIR.size)
        if first+n>self.nslots:raise BuildError('NUP child slots out of bounds')
        seen=set();out={}
        for j in range(first,first+n):
            child=struct.unpack_from('<I',self.toc,self.soff+4*j)[0]
            if child>=self.nd+self.nf:raise BuildError('NUP child index out of bounds')
            if child<self.nd:
                o,l,*_=DIR.unpack_from(self.toc,self.doff+child*DIR.size);name=self.name(o,l);idx=None
            else:
                idx=child-self.nd;name=self.file(idx)[0]
            if name in seen:raise BuildError('Duplicate NUP child name')
            seen.add(name)
            if idx is not None:out[name]=idx
        return out
    def read(self,i,limit=MAX_MODULE):
        _,size,off,stored,digest,codec=self.file(i)
        if size>limit or stored>limit:raise BuildError('NUP executable exceeds preparation budget')
        self.f.seek(off);raw=exact(self.f,stored);data=zstd_decode(raw,size) if codec else raw
        if len(data)!=size or hashlib.sha256(data).digest()!=digest:raise BuildError('NUP executable SHA-256 mismatch')
        return data
    def version_details(self):
        base_rom=self.packages['v0'][1]
        return {v:{'exefs_declared':exe!=NONE,'romfs_declared':rom!=NONE or base_rom!=NONE,
                   'romfs_source':v if rom!=NONE else 'v0' if base_rom!=NONE else None}
                for v,(exe,rom) in sorted(self.packages.items(),key=lambda item:int(item[0][1:]))}
    def require_game_data(self,version):
        details=self.version_details()
        available=', '.join(f"{v} (ExeFS {'yes' if d['exefs_declared'] else 'no'}, RomFS {'yes' if d['romfs_declared'] else 'no'})" for v,d in details.items())
        if version not in details:raise BuildError('Selected update is absent from NUP metadata. Available: '+available)
        if not details[version]['romfs_declared']:raise BuildError('NUP version has no declared RomFS. Available: '+available+'. Use a complete game dump/NUP containing its game data; the builder cannot recreate missing RomFS.')
        if not details[version]['exefs_declared']:raise BuildError('Selected NUP version has no declared ExeFS. Available: '+available)
        return details
    def inspect(self,title,version,dest=None,*,allow_exefs_only=False):
        details=self.version_details()
        if version not in details:raise BuildError('Selected update is absent from NUP metadata. Available: '+', '.join(details))
        if not allow_exefs_only:self.require_game_data(version)
        exe,rom=self.packages[version];base_exe,base_rom=self.packages['v0']
        if exe==NONE:raise BuildError('Selected NUP version has no declared ExeFS. Available: '+', '.join(details))
        nodes=self.children(exe)
        if b'main.npdm' not in nodes:raise BuildError('NUP selected version has no main.npdm')
        npdm=self.read(nodes[b'main.npdm'],1024*1024)
        if program_id(npdm)!=title:raise BuildError('NUP program ID differs from selected title')
        if version!='v0' and base_exe!=NONE:
            bn=self.children(base_exe)
            if b'main.npdm' in bn and program_id(self.read(bn[b'main.npdm'],1024*1024))!=title:raise BuildError('NUP base program ID differs from selected title')
        mods=[(k,i) for k,i in nodes.items() if MODULE.fullmatch(k)]
        names=[k.removesuffix(b'.nso') for k,_ in mods]
        if b'main' not in names or len(set(names))!=len(names):raise BuildError('Missing main or duplicate NUP modules')
        if sum(self.file(i)[1] for _,i in mods)>MAX_TOTAL:raise BuildError('Combined NUP executable budget exceeded')
        if dest is not None:(dest/'main.npdm').write_bytes(npdm)
        result={}
        for name,i in sorted(mods):
            data=self.read(i)
            if len(data)<256 or data[:4]!=b'NSO0':raise BuildError('Invalid NUP NSO executable header')
            result[name.removesuffix(b'.nso').decode('ascii')]=data[0x40:0x50].hex()
            if dest is not None:(dest/name.decode('ascii')).write_bytes(data)
        return {'kind':'nup_exefs','available_versions':sorted(self.packages,key=lambda k:int(k[1:])), 'identity_verified':True,'modules':result,'exefs_hashes_verified':True,'romfs_declared':details[version]['romfs_declared'],'romfs_verified':False,'version_details':details}
