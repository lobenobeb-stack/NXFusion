"""Independent linear BC1–BC5 UNORM block decoder, optional Arm astcenc offline route.
Not a Switch swizzle/mip parser, GPU transcoder, or runtime texture integration.
"""
import struct, subprocess, tempfile
from pathlib import Path
from PIL import Image

FORMATS={'bc1':8,'bc2':16,'bc3':16,'bc4':8,'bc5':16}

def rgb565(c):
    r=(c>>11)&31;g=(c>>5)&63;b=c&31
    return ((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2),255)

def color_block(b,force_four=False):
    a,c,idx=struct.unpack('<HHI',b);p,q=rgb565(a),rgb565(c)
    if a>c or force_four:
        colors=[p,q,tuple((2*x+y)//3 for x,y in zip(p,q)),tuple((x+2*y)//3 for x,y in zip(p,q))]
    else:colors=[p,q,tuple((x+y)//2 for x,y in zip(p,q)),(0,0,0,0)]
    return [colors[(idx>>(2*i))&3] for i in range(16)]

def alpha_block(b):
    a,c=b[:2];idx=int.from_bytes(b[2:8],'little')
    if a>c:pal=[a,c]+[((7-i)*a+i*c)//7 for i in range(1,7)]
    else:pal=[a,c]+[((5-i)*a+i*c)//5 for i in range(1,5)]+[0,255]
    return [pal[(idx>>(3*i))&7] for i in range(16)]

def decode_block(b,fmt):
    if fmt=='bc1':return color_block(b)
    if fmt in ('bc2','bc3'):
        colors=color_block(b[8:],True)
        alpha=[((int.from_bytes(b[:8],'little')>>(4*i))&15)*17 for i in range(16)] if fmt=='bc2' else alpha_block(b[:8])
        return [(*p[:3],a) for p,a in zip(colors,alpha)]
    if fmt=='bc4':return [(v,0,0,255) for v in alpha_block(b)]
    if fmt=='bc5':return [(r,g,0,255) for r,g in zip(alpha_block(b[:8]),alpha_block(b[8:]))]
    raise ValueError('Unsupported BC format (BC6H, BC7 and SNORM require other decoders)')

def decode(data,width,height,fmt):
    fmt=fmt.lower()
    if fmt not in FORMATS:raise ValueError('Only BC1–BC5 UNORM linear blocks supported')
    if not 1<=width<=8192 or not 1<=height<=8192 or width*height>16_777_216:raise ValueError('Image dimensions exceed prototype budget')
    bw=(width+3)//4;bh=(height+3)//4;stride=FORMATS[fmt]
    if len(data)!=bw*bh*stride:raise ValueError('Incorrect compressed block length')
    out=bytearray(width*height*4)
    for y in range(bh):
        for x in range(bw):
            n=(y*bw+x)*stride;pixels=decode_block(data[n:n+stride],fmt)
            for j in range(min(4,height-y*4)):
                for i in range(min(4,width-x*4)):
                    p=((y*4+j)*width+x*4+i)*4;out[p:p+4]=bytes(pixels[j*4+i])
    return bytes(out)

def validate_astc(data,w,h):
    if len(data)<16 or data[:4]!=b'\x13\xab\xa1\x5c' or data[4:7]!=bytes((4,4,1)):
        raise ValueError('Not an ASTC 4x4 2D file')
    sizes=tuple(int.from_bytes(data[i:i+3],'little') for i in (7,10,13))
    if sizes!=(w,h,1) or len(data)!=16+((w+3)//4)*((h+3)//4)*16:raise ValueError('ASTC size mismatch')

def transcode(data,width,height,fmt,encoder,out,srgb=False,log=print,decoder=None):
    # BC4/5 channel and normal-map semantics are not safely inferable; keep as decoded data.
    if fmt.lower() not in ('bc1','bc2','bc3'):raise ValueError('Offline ASTC color conversion supports BC1–BC3 only')
    pixels=decode_native(data,width,height,fmt,decoder) if decoder else decode(data,width,height,fmt);out=Path(out)
    if out.exists():raise ValueError('Output already exists')
    encoder=Path(encoder).resolve()
    if not encoder.is_file():raise ValueError('Select an installed, trusted astcenc executable')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);Image.frombytes('RGBA',(width,height),pixels).save(p/'in.png')
        cmd=[str(encoder),'-cs' if srgb else '-cl',str(p/'in.png'),str(p/'out.astc'),'4x4','-medium']
        r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=600,check=False)
        log(r.stdout)
        if r.returncode or not (p/'out.astc').is_file():raise ValueError('ASTC encoder failed')
        raw=(p/'out.astc').read_bytes();validate_astc(raw,width,height)
        with out.open('xb') as f:f.write(raw)


def decode_native(data,width,height,fmt,decoder):
    """Invoke the explicitly selected local C++ helper; no implicit PATH execution."""
    fmt=fmt.lower()
    if fmt not in FORMATS or not 1<=width<=8192 or not 1<=height<=8192 or width*height>16_777_216:
        raise ValueError('Unsupported format or dimensions')
    if len(data)!=((width+3)//4)*((height+3)//4)*FORMATS[fmt]:raise ValueError('Incorrect compressed block length')
    exe=Path(decoder).absolute()
    if not exe.is_file():raise ValueError('Select a compiled trusted fusion_texture helper')
    try:
        r=subprocess.run([str(exe),fmt,str(width),str(height)],input=data,capture_output=True,timeout=60)
    except subprocess.TimeoutExpired as e:raise ValueError('Native texture decoder timed out') from e
    if r.returncode or len(r.stdout)!=width*height*4:
        raise ValueError('Native texture decoder failed: '+r.stderr.decode('utf-8','replace')[-1000:])
    return r.stdout
