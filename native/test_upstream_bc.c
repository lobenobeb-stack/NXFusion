/* Optional test against the actual, separately installed Windows runtime C source. */
#include "bc_soft.h"
#include <assert.h>
#include <stdint.h>
#include <string.h>
int main(void){
    uint8_t bc1[16]={0,248,0,0,0,0,0,0,0,248,0,0,0,0,0,0};
    uint8_t out[144];int bpp=0;nvn_bc_soft=1;nvn_bc_astc=0;
    assert(bc_soft_target(130,&bpp)==70&&bpp==4);
    assert(bc_soft_target(131,&bpp)==71&&bpp==4);
    assert(bc_soft_target(140,&bpp)==10&&bpp==1);
    assert(bc_soft_target(142,&bpp)==30&&bpp==2);
    assert(bc_soft_rows(130,3)==4);
    memset(out,0xcc,sizeof out);assert(bc_soft_decode(130,bc1,16,5,3,out,32)==0);
    for(int i=0;i<128;i+=4)assert(out[i]==255&&out[i+1]==0&&out[i+2]==0&&out[i+3]==255);
    for(int i=128;i<144;i++)assert(out[i]==0xcc);
    nvn_bc_astc=1;assert(bc_soft_target(130,&bpp)==204&&bpp==4);assert(bc_soft_target(131,&bpp)==186&&bpp==4);assert(bc_soft_rows(130,3)==1);
    memset(out,0xcc,sizeof out);assert(bc_soft_decode(130,bc1,16,5,3,out,32)==0);
    for(int i=32;i<144;i++)assert(out[i]==0xcc);
    return 0;
}
