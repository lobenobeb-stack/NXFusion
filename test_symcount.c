#include "fusion_symcount.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static void put32(uint8_t *p, uint32_t n) { for (unsigned i=0;i<4;i++) p[i]=(uint8_t)(n>>(8*i)); }
int main(void) {
    uint8_t im[4096]={0}; unsigned n=999;
    put32(im+64, 2); put32(im+68, 3);
    assert(fusion_symcount(im,sizeof im,256,512,1,64,&n)&&n==3); /* gap has padding */
    assert(fusion_symcount(im,sizeof im,512,256,1,64,&n)&&n==3); /* reverse order */
    assert(fusion_symcount(im,sizeof im,256,328,0,0,&n)&&n==3); /* legacy */
    assert(!fusion_symcount(im,sizeof im,512,256,0,0,&n));
    assert(!fusion_symcount(im,sizeof im,4080,100,1,64,&n));
    assert(!fusion_symcount(im,sizeof im,256,4096,1,64,&n));
    assert(!fusion_symcount(im,sizeof im,256,512,1,4092,&n));
    assert(!fusion_symcount(im,sizeof im,256,512,1,UINT64_MAX,&n));
    assert(!fusion_symcount(im,sizeof im,256,512,1,64,NULL));
    put32(im+68,0); assert(!fusion_symcount(im,sizeof im,256,512,1,64,&n));
    put32(im+68,UINT32_MAX); assert(!fusion_symcount(im,sizeof im,256,512,1,64,&n));
    put32(im+68,3); put32(im+64,0); assert(!fusion_symcount(im,sizeof im,256,512,1,64,&n));
    put32(im+64,2); assert(!fusion_symcount(im,sizeof im,4050,512,1,64,&n));
    assert(!fusion_symcount(im,sizeof im,256,256,0,0,&n));
    puts("14 symbol-count assertions passed");
}
