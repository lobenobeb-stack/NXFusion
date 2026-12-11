#include "runtime_texture.h"
#include <assert.h>
#include <string.h>
int main(void){
    uint8_t source[48];memset(source,0,sizeof source);
    /* BC5: two independent alpha blocks, constant R=173,G=77. 5x3, two blocks. */
    source[0]=source[16]=173;source[8]=source[24]=77;
    fx_input_level mip={5,3,0,48};fx_policy p={30,0,0,1,0,0};fx_texture* t=0;size_t n=0;char err[128];
    assert(fx_texture_prepare(source,sizeof source,FX_BC5,&mip,1,&p,&t,err,sizeof err)==FX_OK);
    assert(fx_texture_format(t)==FX_RG8);const uint8_t* b=fx_texture_bytes(t,&n);assert(n==30);
    for(size_t i=0;i<n;i+=2)assert(b[i]==173&&b[i+1]==77);
    const fx_output_level* l=fx_texture_levels(t,&n);assert(n==1&&l[0].row_pitch==10);fx_texture_free(t);t=0;
    p.output_budget=29;assert(fx_texture_prepare(source,sizeof source,FX_BC5,&mip,1,&p,&t,err,sizeof err)==FX_BUDGET&&!t);
    p.output_budget=32;p.native_bc=1;assert(fx_texture_prepare(source,sizeof source,FX_BC5,&mip,1,&p,&t,err,sizeof err)==FX_OK);
    b=fx_texture_bytes(t,&n);assert(fx_texture_format(t)==FX_BC5&&n==32&&!memcmp(b,source,32));fx_texture_free(t);t=0;
    p.srgb=1;assert(fx_texture_prepare(source,sizeof source,FX_BC5,&mip,1,&p,&t,err,sizeof err)==FX_INVALID&&!t);p.srgb=0;p.native_bc=0;
    memset(source,0,sizeof source);source[0]=source[8]=198;p.output_budget=15;
    assert(fx_texture_prepare(source,sizeof source,FX_BC4,&mip,1,&p,&t,err,sizeof err)==FX_OK);b=fx_texture_bytes(t,&n);assert(n==15&&fx_texture_format(t)==FX_R8);for(size_t i=0;i<n;i++)assert(b[i]==198);fx_texture_free(t);t=0;
    /* BC1 exact fallback now requires no compressed staging copy. */
    memset(source,0,sizeof source);source[1]=source[9]=248;p.allow_experimental_astc=0;p.output_budget=60;
    assert(fx_texture_prepare(source,sizeof source,FX_BC1,&mip,1,&p,&t,err,sizeof err)==FX_OK);b=fx_texture_bytes(t,&n);assert(n==60&&fx_texture_format(t)==FX_RGBA8);for(size_t i=0;i<n;i+=4)assert(b[i]==255&&b[i+1]==0&&b[i+2]==0&&b[i+3]==255);fx_texture_free(t);
    return 0;
}
