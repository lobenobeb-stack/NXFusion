/* Original synthetic corpus for the separately obtained, pinned CPU renderer. */
#include "bc_soft.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
static uint32_t state=0x4e584659u;
static unsigned byte(void){state=state*1664525u+1013904223u;return state>>24;}
int main(void){
#ifdef _WIN32
    if(_setmode(_fileno(stdout),_O_BINARY)==-1)return 2;
#endif
    const uint32_t formats[]={130,131,132,133,134,135,140,141,142,143,150,151,152,153};
    /* 128 fixed-size records per format: decoded pixels, then actual upload output. */
    for(unsigned f=0;f<sizeof(formats)/sizeof(formats[0]);++f){
        uint32_t pf=formats[f];state=0x4e584659u+(f/2)*37u;
        for(unsigned n=0;n<128;++n){
            uint8_t block[16],raw[128],out[128];int bpp=0;
            for(unsigned i=0;i<16;++i)block[i]=(uint8_t)byte();
            if(n==0)memset(block,0,sizeof block);
            if(n==1)memset(block,255,sizeof block);
            if(n==3&&pf<=131){memset(block,0,sizeof block);block[1]=0xf8;}
            if(n==2&&pf<=135){memset(block,0,sizeof block);unsigned o=pf<=131?0:8;block[o]=255;block[o+1]=255;memset(block+o+4,0xe4,4);if(o)memset(block,255,8);}
            memset(raw,0,sizeof raw);memset(out,0,sizeof out);
            nvn_bc_soft=1;nvn_bc_astc=0;
            if(!bc_soft_target(pf,&bpp)||bpp<1||bpp>8||bc_soft_block(pf,block,raw,(size_t)bpp*4))return 3;
            if(n==3&&pf<=131)for(unsigned i=0;i<16;i++)if(raw[i*4]!=255||raw[i*4+1]||raw[i*4+2]||raw[i*4+3]!=255)return 7;
            nvn_bc_astc=1;
            if(!bc_soft_target(pf,&bpp)||bpp<1||bpp>8||bc_soft_out_block(pf,block,out,(size_t)bpp*4))return 4;
            /* Exercise the production staging decoder with padded source and destination rows. */
            const size_t tight=(size_t)bpp*4, rows=bc_soft_rows(pf,4), pitch=tight+8;
            uint8_t padded_src[32], padded_dst[192];
            if(!rows||rows>4||pitch*rows>sizeof padded_dst)return 8;
            memset(padded_src,0x6d,sizeof padded_src);memcpy(padded_src,block,16);
            memset(padded_dst,0xa5,sizeof padded_dst);
            if(bc_soft_decode(pf,padded_src,sizeof padded_src,4,4,padded_dst,pitch))return 9;
            for(size_t y=0;y<rows;y++){
                if(memcmp(padded_dst+y*pitch,out+y*tight,tight))return 10;
                for(size_t x=tight;x<pitch;x++)if(padded_dst[y*pitch+x]!=0xa5)return 11;
            }
            for(size_t x=pitch*rows;x<sizeof padded_dst;x++)if(padded_dst[x]!=0xa5)return 12;
            if(fwrite(raw,1,128,stdout)!=128||fwrite(out,1,128,stdout)!=128)return 5;
        }
    }
    return fflush(stdout)==0?0:6;
}
