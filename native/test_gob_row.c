#define _POSIX_C_SOURCE 200809L
#include "fusion_gob_row.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static void reference(uint8_t *bl,uint8_t *lin,uint32_t bytes,uint64_t block,const uint16_t x[4],int to_linear) {
    uint32_t full=bytes/16, tail=bytes%16;
    if(to_linear){
        for(uint32_t j=0;j<full;j++)memcpy(lin+j*16,bl+(j/4)*block+x[j%4],16);
        if(tail)memcpy(lin+full*16,bl+(full/4)*block+x[full%4],tail);
    }else{
        for(uint32_t j=0;j<full;j++)memcpy(bl+(j/4)*block+x[j%4],lin+j*16,16);
        if(tail)memcpy(bl+(full/4)*block+x[full%4],lin+full*16,tail);
    }
}
static uint32_t state=123456789;
static uint8_t rnd(void){state^=state<<13;state^=state>>17;state^=state<<5;return (uint8_t)state;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (double)t.tv_sec+t.tv_nsec*1e-9;}
static volatile unsigned sink;
static void (*volatile base_fn)(uint8_t*,uint8_t*,uint32_t,uint64_t,const uint16_t*,int)=reference;
static void (*volatile new_fn)(uint8_t*,uint8_t*,uint32_t,uint64_t,const uint16_t*,int)=fusion_gob_row;
int main(void){
    const uint16_t xs[2][4]={{0,32,256,288},{0,64,256,320}};
    unsigned cases=0;
    for(unsigned order=0;order<2;order++)for(unsigned stride=512;stride<=4096;stride*=2){
        size_t cap=9*stride+512;
        uint8_t *a=malloc(cap),*b=malloc(cap),*src=malloc(cap),*l=malloc(600),*m=malloc(600),*r=malloc(600);
        if(!a||!b||!src||!l||!m||!r)return 2;
        for(size_t i=0;i<cap;i++)src[i]=rnd();
        for(size_t i=0;i<600;i++)r[i]=rnd();
        for(unsigned n=0;n<=513;n++)for(unsigned align=0;align<4;align++){
            memset(l,0xA5,600);memset(m,0xA5,600);
            reference(src+align,l+align,n,stride,xs[order],1);
            fusion_gob_row(src+align,m+align,n,stride,xs[order],1);
            if(memcmp(l,m,600))return 3;
            memset(a,0x5A,cap);memset(b,0x5A,cap);
            reference(a+align,r+align,n,stride,xs[order],0);
            fusion_gob_row(b+align,r+align,n,stride,xs[order],0);
            if(memcmp(a,b,cap))return 4;
            cases+=2;
        }
        free(a);free(b);free(src);free(l);free(m);free(r);
    }
    printf("%u exact row copy cases passed\n",cases);
    const unsigned n=4096, reps=250000;size_t cap=(n/64)*512;
    uint8_t *b=malloc(cap),*l=malloc(n);if(!b||!l)return 5;
    for(size_t i=0;i<cap;i++)b[i]=rnd();
    memset(l,0,n);
    for(unsigned order=0;order<2;order++)for(unsigned trial=0;trial<5;trial++){
        double elapsed[2];for(unsigned pass=0;pass<2;pass++){
            unsigned which=(pass+trial)%2;double t=now();
            for(unsigned j=0;j<reps;j++){(which?new_fn:base_fn)(b,l,n,512,xs[order],1);sink+=l[j%n];}
            elapsed[which]=now()-t;
        }
        printf("order=%u trial=%u baseline_ms=%.3f candidate_ms=%.3f speedup=%.3f\n",order,trial,elapsed[0]*1000,elapsed[1]*1000,elapsed[0]/elapsed[1]);
    }
    free(b);free(l);return 0;
}
