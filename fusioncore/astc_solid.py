"""Exact LDR ASTC void-extent encoding for constant BC1–BC3 blocks ONLY.
Reject mixed color blocks rather than replace detail with a block average.
No runtime upload or GPU validation is implied.
"""
import struct
from .texture import FORMATS,decode_block,validate_astc
VOID_EXTENT=bytes.fromhex('fcfdffffffffffff')

def encode_block(pixels):
    if len(pixels)!=16 or any(len(p)!=4 or any(not isinstance(v,int) or not 0<=v<=255 for v in p) for p in pixels):raise ValueError('Expected sixteen RGBA8 pixels')
    if any(p!=pixels[0] for p in pixels):raise ValueError('Nonconstant block: use a full ASTC encoder or decoded texture')
    return VOID_EXTENT+struct.pack('<4H',*(v*257 for v in pixels[0]))

def transcode_solid(data,w,h,fmt):
    if fmt not in ('bc1','bc2','bc3') or not 1<=w<=8192 or not 1<=h<=8192 or w*h>16777216:raise ValueError('Unsupported dimensions or BC format')
    stride=FORMATS[fmt];count=((w+3)//4)*((h+3)//4)
    if len(data)!=stride*count:raise ValueError('Incorrect compressed block length')
    raw=bytearray(bytes.fromhex('13aba15c040401')+w.to_bytes(3,'little')+h.to_bytes(3,'little')+b'\x01\x00\x00')
    for i in range(count):raw+=encode_block(decode_block(data[i*stride:(i+1)*stride],fmt))
    validate_astc(raw,w,h);return bytes(raw)
