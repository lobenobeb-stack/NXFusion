#include "runtime_texture.h"
#include <assert.h>
#include <string.h>
#include <stdint.h>
int main(void){
    /* 5x7: 2 blocks x 2 block rows. Mip 2x3 follows a padded gap. */
    uint8_t data[80]; memset(data,0xcc,sizeof data);
    const uint8_t red[8]={0,248,0,0,0,0,0,0};
    memcpy(data+3,red,8);memcpy(data+11,red,8);memcpy(data+27,red,8);memcpy(data+35,red,8);memcpy(data+60,red,8);
    fx_input_level m[2]={{5,7,3,24},{2,3,60,8}};
    fx_policy p={1024,1024,1,0,0,0};fx_texture* t=NULL;char err[128];size_t n=0;
    assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_OK);
    assert(fx_texture_format(t)==FX_BC1);const uint8_t* b=fx_texture_bytes(t,&n);assert(n==40);
    for(size_t i=0;i<n;i+=8)assert(!memcmp(b+i,red,8));
    const fx_output_level* lv=fx_texture_levels(t,&n);assert(n==2&&lv[0].row_pitch==16&&lv[1].offset==32);fx_texture_free(t);t=NULL;
    p.native_bc=0;p.srgb=1;p.allow_experimental_astc=1;
    assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_OK);
    assert(fx_texture_format(t)==FX_RGBA8&&fx_texture_srgb(t));b=fx_texture_bytes(t,&n);assert(n==(35+6)*4);
    for(size_t i=0;i<n;i+=4)assert(b[i]==255&&b[i+1]==0&&b[i+2]==0&&b[i+3]==255);
    fx_texture_free(t);t=NULL;p.srgb=0;
    assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_OK);assert(fx_texture_format(t)==FX_ASTC4);fx_texture_bytes(t,&n);assert(n==80);fx_texture_free(t);t=NULL;
    p.staging_budget=0;assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_OK);assert(fx_texture_format(t)==FX_ASTC4);fx_texture_bytes(t,&n);assert(n==80);fx_texture_free(t);t=NULL;
    /* Reject an alpha/color block at strict quality and preserve original pixels. */
    {const uint8_t complex[16]={0xf0,0xf0,0x0f,0x0f,0xf0,0xf0,0x0f,0x0f,0,0xf8,0xe0,7,0xe4,0xe4,0xe4,0xe4};
    fx_input_level one={4,4,0,16};fx_texture *exact=NULL;assert(fx_texture_prepare(complex,16,FX_BC2,&one,1,&p,&t,err,sizeof err)==FX_OK);assert(fx_texture_format(t)==FX_RGBA8);
    p.allow_experimental_astc=0;assert(fx_texture_prepare(complex,16,FX_BC2,&one,1,&p,&exact,err,sizeof err)==FX_OK);
    size_t msize=0;const uint8_t* a=fx_texture_bytes(t,&n);const uint8_t* e=fx_texture_bytes(exact,&msize);assert(n==64&&msize==n&&!memcmp(a,e,n));fx_texture_free(exact);fx_texture_free(t);t=NULL;p.allow_experimental_astc=1;}
    p.staging_budget=1024;
    assert(fx_texture_prepare(data,67,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_INVALID&&!t);
    m[1].offset=40;assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_INVALID&&!t);m[1].offset=60;
    m[0].row_pitch=SIZE_MAX;assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_INVALID&&!t);m[0].row_pitch=24;
    p.output_budget=10;assert(fx_texture_prepare(data,sizeof data,FX_BC1,m,2,&p,&t,err,sizeof err)==FX_BUDGET&&!t);
    assert(fx_texture_prepare(data,sizeof data,FX_RGBA8,m,2,&p,&t,err,sizeof err)==FX_INVALID&&!t);
    fx_texture_free(NULL);return 0;
}
