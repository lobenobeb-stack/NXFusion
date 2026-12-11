#include <metal_stdlib>
using namespace metal;
// Experimental linear LDR 4x4 two-mode encoder. The caller must validate all
// lengths, dimensions, error flags, and device support before texture upload.
uint astc_dist(uint4 a,uint4 b){int4 d=int4(a)-int4(b);return uint(d.x*d.x+d.y*d.y+d.z*d.z+d.w*d.w);}
void astc_put(thread uchar* dst,uint offset,uint n,uint v){for(uint j=0;j<n;j++)if((v>>j)&1u)dst[(offset+j)/8]|=uchar(1u<<((offset+j)%8));}
uint4 astc_interp(uint4 a,uint4 b,uint w){return ((a*257u*(64u-w)+b*257u*w+32u)>>6)>>8;}
// Shared block encoder used by the original RGBA path and fused BC path.
uint astc_candidate(thread const uint4* p,uint4 a,uint4 b,bool rgb,thread uchar* out){
    const uint w2[4]={0,21,43,64},w3[8]={0,9,18,27,37,46,55,64};
    uint bits=rgb?3:2,count=1u<<bits,channels=rgb?3:4;
    for(uint i=0;i<16;i++)out[i]=0;
    astc_put(out,0,11,rgb?0x53:0x42);astc_put(out,13,4,rgb?8:12);
    for(uint c=0;c<channels;c++){astc_put(out,17+16*c,8,a[c]);astc_put(out,25+16*c,8,b[c]);}
    uint4 palette[8];for(uint i=0;i<count;i++)palette[i]=astc_interp(a,b,rgb?w3[i]:w2[i]);
    uint maximum=0;
    for(uint i=0;i<16;i++){uint best=0,err=0xffffffffu,peak=256;
        for(uint j=0;j<count;j++){uint d=astc_dist(p[i],palette[j]);uint4 delta=uint4(abs(int4(p[i])-int4(palette[j])));uint m=max(max(delta.x,delta.y),max(delta.z,delta.w));if(m<peak||(m==peak&&d<err)){err=d;peak=m;best=j;}}
        uint4 delta=uint4(abs(int4(p[i])-int4(palette[best])));maximum=max(maximum,max(max(delta.x,delta.y),max(delta.z,delta.w)));
        for(uint j=0;j<bits;j++)if((best>>j)&1u){uint pos=127-bits*i-j;out[pos/8]|=uchar(1u<<(pos%8));}}
    return maximum;
}
uint encode_astc_block(thread const uint4* p,thread uchar* out){
    uint4 a=p[0],b=a;uint far=0;bool opaque=true;
    bool uniform=true;for(uint i=0;i<16;i++){opaque=opaque&&p[i].w==255;uniform=uniform&&all(p[i]==a);}
    if(uniform){for(uint i=0;i<16;i++)out[i]=0;astc_put(out,0,11,0x42);astc_put(out,13,4,12);for(uint c=0;c<4;c++){astc_put(out,17+16*c,8,a[c]);astc_put(out,25+16*c,8,a[c]);}return 0;}
    for(uint i=0;i<16;i++){for(uint j=i+1;j<16;j++){uint d=astc_dist(p[i],p[j]);if(d>far){far=d;a=p[i];b=p[j];}}}
    if(a.x+a.y+a.z>b.x+b.y+b.z){uint4 tmp=a;a=b;b=tmp;}
    uint maximum=astc_candidate(p,a,b,false,out);
    if(opaque){uchar other[16];uint e=astc_candidate(p,a,b,true,other);if(e<maximum){for(uint i=0;i<16;i++)out[i]=other[i];maximum=e;}}
    return maximum;
}
kernel void fusion_astc_fast(device const uchar4* rgba [[buffer(0)]],device uchar* astc [[buffer(1)]],device uint* errors [[buffer(2)]],constant uint2& size [[buffer(3)]],uint2 block [[thread_position_in_grid]]){
    uint2 blocks=(size+3)/4;if(any(block>=blocks))return;
    uint4 p[16];for(uint j=0;j<4;j++)for(uint i=0;i<4;i++){uint2 q=min(block*4+uint2(i,j),size-1);p[j*4+i]=uint4(rgba[q.y*size.x+q.x]);}
    uchar out[16];uint maximum=encode_astc_block(p,out);
    uint index=block.y*blocks.x+block.x;for(uint i=0;i<16;i++)astc[index*16+i]=out[i];errors[index]=maximum;
}

// BC1=1, BC2=2, BC3=3. Linear tightly packed UNORM only. The host checks
// dimensions, buffer lengths, format, command status and every error value.
uint bc_read16(device const uchar* p){return uint(p[0])|(uint(p[1])<<8);}
uint bc_read32(device const uchar* p){return bc_read16(p)|(bc_read16(p+2)<<16);}
uint4 bc_rgb565(uint v){uint r=(v>>11)&31,g=(v>>5)&63,b=v&31;return uint4((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2),255);}
uint4 bc_pixel(device const uchar* p,uint i,uint fmt){
    device const uchar* c=p+(fmt==1?0:8);uint a=bc_read16(c),b=bc_read16(c+2),ix=(bc_read32(c+4)>>(2*i))&3;
    uint4 x=bc_rgb565(a),y=bc_rgb565(b),v;
    if(ix==0)v=x;else if(ix==1)v=y;else if(a>b||fmt!=1)v=ix==2?(2*x+y)/3:(x+2*y)/3;else v=ix==2?(x+y)/2:uint4(0);
    if(fmt==2){v.a=((uint(p[i/2])>>(4*(i%2)))&15)*17;}
    if(fmt==3){uint aa=p[0],ab=p[1];ulong bits=0;for(uint k=0;k<6;k++)bits|=ulong(p[k+2])<<(8*k);uint ai=uint((bits>>(3*i))&7);
        if(ai==0)v.a=aa;else if(ai==1)v.a=ab;else if(aa>ab)v.a=((8-ai)*aa+(ai-1)*ab)/7;else if(ai<6)v.a=((6-ai)*aa+(ai-1)*ab)/5;else v.a=ai==6?0:255;}
    return v;
}
kernel void fusion_bc_astc_fast(device const uchar* bc [[buffer(0)]],device uchar* astc [[buffer(1)]],device uint* errors [[buffer(2)]],constant uint2& size [[buffer(3)]],constant uint& fmt [[buffer(4)]],uint2 block [[thread_position_in_grid]]){
    uint2 blocks=(size+3)/4;if(any(block>=blocks))return;
    uint index=block.y*blocks.x+block.x;if(fmt<1||fmt>3){errors[index]=0xffffffffu;return;}
    device const uchar* src=bc+index*(fmt==1?8:16);uint2 visible=min(uint2(4),size-block*4);
    uint4 pixels[16];for(uint y=0;y<4;y++)for(uint x=0;x<4;x++)pixels[y*4+x]=bc_pixel(src,min(y,visible.y-1)*4+min(x,visible.x-1),fmt);
    uchar out[16];uint maximum=encode_astc_block(pixels,out);
    for(uint i=0;i<16;i++)astc[index*16+i]=out[i];errors[index]=maximum;
}
