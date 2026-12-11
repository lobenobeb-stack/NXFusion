#include <metal_stdlib>
using namespace metal;
// RGBA8 -> ASTC LDR 4x4 solid-color blocks only. Host must check ALL flags
// before uploading any ASTC texture; mixed blocks require a full encoder.
// Requires validated buffer lengths and nonzero bounded dimensions.
kernel void fusion_astc_solid(device const uchar4* rgba [[buffer(0)]],
 device uchar* astc [[buffer(1)]],device uint* valid [[buffer(2)]],
 constant uint2& size [[buffer(3)]],uint2 b [[thread_position_in_grid]]) {
 uint2 blocks=(size+3)/4;if(any(b>=blocks))return;
 uint idx=b.y*blocks.x+b.x;uint2 p=b*4;uchar4 c=rgba[p.y*size.x+p.x];
 for(uint y=0;y<4;y++)for(uint x=0;x<4;x++){
   uint2 q=min(p+uint2(x,y),size-1);
   if(any(rgba[q.y*size.x+q.x]!=c)){valid[idx]=0;return;}
 }
 device uchar* o=astc+16*idx;
 o[0]=0xfc;o[1]=0xfd;for(uint i=2;i<8;i++)o[i]=0xff;
 for(uint i=0;i<4;i++){o[8+2*i]=c[i];o[9+2*i]=c[i];}
 valid[idx]=1;
}
