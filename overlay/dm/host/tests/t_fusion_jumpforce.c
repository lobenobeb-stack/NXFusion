#include <assert.h>
#include <stdio.h>
#include "fusion_jumpforce.h"
static const uint64_t base=0x100000000ull, span=0x8000000ull, orig=0x6000000ull;
static uint64_t shift, slot, object, dependency;
static int fail, reads;
static int reader(uint64_t b,int64_t o,uint64_t *v) {
    uint64_t a=b+(uint64_t)o;
    reads++;
    if(a==base+FUSION_JF_SLOT){if(fail==1)return 0;*v=slot;return 1;}
    if(a==base+FUSION_JF_GLOBAL+shift){if(fail==2)return 0;*v=object;return 1;}
    if(a==object+FUSION_JF_FIELD){if(fail==3)return 0;*v=dependency;return 1;}
    assert(0);return 0;
}
static const char *probe(void){return fusion_jf_diagnose(base,span,orig,orig+shift,shift,3,reader);}
#define EXPECT(x,y) assert(!strcmp((x),(y)))
int main(void){
    assert(fusion_jf_match("main",FUSION_JF_BUILD,FUSION_JF_PC,0,0));
    assert(!fusion_jf_match("sdk",FUSION_JF_BUILD,FUSION_JF_PC,0,0));
    assert(!fusion_jf_match("main","different",FUSION_JF_PC,0,0));
    assert(!fusion_jf_match("main",FUSION_JF_BUILD,FUSION_JF_PC,1,0));
    assert(!fusion_jf_match("main",FUSION_JF_BUILD,FUSION_JF_PC,0,1));
    assert(!fusion_jf_match("main",FUSION_JF_BUILD,FUSION_JF_PC+4,0,0));
    EXPECT(fusion_jf_diagnose(base,span,orig,orig,0,1,reader),"layout-unverified");
    EXPECT(fusion_jf_diagnose(base,span,orig,orig+1,1,3,reader),"layout-unverified");
    EXPECT(fusion_jf_diagnose(base,span,orig,orig+0x4000,0x4000,3,reader),"layout-unverified");
    EXPECT(fusion_jf_diagnose(base,span,orig,orig+0x1000,0,3,reader),"layout-unverified");
    EXPECT(fusion_jf_diagnose(base,8,orig,orig,0,3,reader),"module-range-invalid");
    EXPECT(fusion_jf_diagnose(UINT64_MAX,span,orig,orig,0,3,reader),"module-range-invalid");
    assert(reads==0);
    for(shift=0;shift<=0x3000;shift+=0x1000){
        slot=base+FUSION_JF_GLOBAL+shift;object=0;fail=0;
        EXPECT(probe(),"global-object-null");
        fail=1;EXPECT(probe(),"slot-unreadable");fail=2;EXPECT(probe(),"global-unreadable");fail=0;
        slot++;EXPECT(probe(),"slot-relocation-mismatch");slot--;
        object=UINT64_MAX-7;EXPECT(probe(),"object-pointer-invalid");
        object=0x200000000ull;dependency=0;
        EXPECT(probe(),"dependency-null");fail=3;EXPECT(probe(),"dependency-unreadable");fail=0;
        dependency=0x300000000ull;EXPECT(probe(),"dependency-nonnull");
    }
    puts("Jump Force probe: 12 guards and 32 pointer-chain assertions passed");
}
