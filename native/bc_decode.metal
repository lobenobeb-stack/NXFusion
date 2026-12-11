#include <metal_stdlib>
using namespace metal;
// Prototype compute decoder: linear BC1/BC3 blocks to RGBA8, not an ASTC encoder.
// Buffer sizes must be validated by the host before dispatch (host integration pending).
uint read16(device const uchar* p) {return uint(p[0]) | (uint(p[1])<<8);}
uint read32(device const uchar* p) {return read16(p) | (read16(p+2)<<16);}
uint4 unpack565(uint v) {uint r=(v>>11)&31,g=(v>>5)&63,b=v&31;return uint4((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2),255);}
kernel void fusion_bc_decode(device const uchar* source [[buffer(0)]],device uchar4* dest [[buffer(1)]],constant uint2& size [[buffer(2)]],constant uint& bc3 [[buffer(3)]],uint2 p [[thread_position_in_grid]]) {
    if (any(p>=size)) return;
    uint pixel=(p.y%4)*4+(p.x%4),blocks=(size.x+3)/4;
    device const uchar* block=source+((p.y/4)*blocks+p.x/4)*(bc3?16:8);
    device const uchar* c=block+(bc3?8:0);uint a=read16(c),b=read16(c+2),ix=(read32(c+4)>>(2*pixel))&3;
    uint4 x=unpack565(a),y=unpack565(b),v;
    if(ix==0)v=x;else if(ix==1)v=y;else if(a>b || bc3) v=ix==2?(2*x+y)/3:(x+2*y)/3;else v=ix==2?(x+y)/2:uint4(0);
    if(bc3){uint aa=block[0],ab=block[1];ulong bits=0;for(uint i=0;i<6;++i)bits|=ulong(block[i+2])<<(8*i);uint ai=uint((bits>>(3*pixel))&7);uint al;
        if(ai==0)al=aa;else if(ai==1)al=ab;else if(aa>ab)al=((8-ai)*aa+(ai-1)*ab)/7;else if(ai<6)al=((6-ai)*aa+(ai-1)*ab)/5;else al=ai==6?0:255;v.a=al;}
    dest[p.y*size.x+p.x]=uchar4(v);
}
