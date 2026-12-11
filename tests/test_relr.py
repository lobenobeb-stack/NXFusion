"""Compile actual loader RELR walker and descriptor parser, with synthetic guest images."""
from pathlib import Path
import subprocess,tempfile,shutil
root=Path(__file__).resolve().parents[1]
s=(root/'overlay/dm/host/loader.c').read_text()
code=r'''
#include <stdint.h>
#if defined(__APPLE__)
/* ELF64 dynamic and relocation record layouts; synthetic guest data on Darwin. */
typedef struct { int64_t d_tag; union { uint64_t d_val; uint64_t d_ptr; } d_un; } Elf64_Dyn;
typedef struct { uint64_t r_offset; uint64_t r_info; int64_t r_addend; } Elf64_Rela;
#define DT_PLTRELSZ 2
#define DT_RELA 7
#define DT_RELASZ 8
#define DT_JMPREL 23
#define DT_RELRSZ 35
#define DT_RELR 36
_Static_assert(sizeof(Elf64_Dyn) == 16, "ELF64 dynamic record layout");
_Static_assert(sizeof(Elf64_Rela) == 24, "ELF64 relocation record layout");
#else
#include <elf.h>
#endif
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <setjmp.h>
#include "fusion_symcount.h"
typedef struct {uint8_t *base; size_t size; uint64_t text_end,key_page_off; const char *name; const Elf64_Dyn *dyn;} module_t;
static jmp_buf trap;
#define die(...) longjmp(trap,1)
'''+s[s.index('static int fusion_write_slot('):s.index('// The address a symbol relocation')]+s[s.index('typedef struct { const Elf64_Rela *tab[2]'):s.index('// NXFusion: do not treat TLS')]+r'''
static _Alignas(8) uint8_t image[0x9000];
static module_t m={.base=image,.size=sizeof image,.text_end=0x3000,.key_page_off=0x8000,.name="synthetic"};
static void put(uint64_t o,uint64_t v){memcpy(image+o,&v,8);}
static uint64_t get(uint64_t o){uint64_t v;memcpy(&v,image+o,8);return v;}
static void reject(uint64_t table,uint64_t size,uint64_t first,uint64_t second){
    memset(image,0,sizeof image); put(0x1000,first);put(0x1008,second);put(0x4000,7);
    if(setjmp(trap)==0){relr_apply(&m,table,size,0x100);assert(0);} assert(get(0x4000)==7);
}
static void desc(uint64_t tag,uint64_t off,uint64_t size,int invalid){
    Elf64_Dyn d[3]={{.d_tag=tag,.d_un.d_ptr=off},{.d_tag=tag==DT_RELA?DT_RELASZ:tag==DT_JMPREL?DT_PLTRELSZ:DT_RELRSZ,.d_un.d_val=size},{0}};
    m.dyn=d; if(setjmp(trap)){assert(invalid);return;} relocs_t r=relocs_of(&m);assert(!invalid); if(tag==DT_RELR)assert(r.relrsz==size);else assert(r.n[tag==DT_JMPREL]==size/24);
}
int main(void){
    put(0x1000,0x4000);put(0x1008,1|(1ull<<1)|(1ull<<63));put(0x1010,0x4400);
    put(0x4000,5);put(0x4008,9);put(0x41f8,11);put(0x4400,15);
    assert(relr_apply(&m,0x1000,24,0x100)==4);assert(get(0x4000)==0x105);assert(get(0x4008)==0x109);assert(get(0x41f8)==0x10b);assert(get(0x4400)==0x10f);
    assert(relr_apply(&m,0x1000,24,(uint64_t)-0x100)==4);assert(get(0x4000)==5);assert(get(0x4400)==15);
    put(0x1000,0x7ff0);put(0x1008,3);assert(relr_apply(&m,0x1000,16,1)==2);assert(get(0x7ff8)==1);
    reject(0x1000,16,0x4000,0x8000);reject(0x1000,16,0x4000,0x3000);reject(0x1000,16,0x4000,0x4000);reject(0x1000,16,0x4000,0x4002);reject(0x1000,16,3,0x4000);reject(0x1000,16,0x4000,UINT64_MAX-1);reject(0x1000,15,0x4000,3);reject(0x1001,16,0x4000,3);reject(0x7ff8,16,0x4000,3);
    // A table placed in writable guest data may not relocate its own entries.
    put(0x5000,0x5000); if(setjmp(trap)==0){relr_apply(&m,0x5000,8,1);assert(0);} assert(get(0x5000)==0x5000);
    desc(DT_RELA,0x1000,48,0);desc(DT_JMPREL,0x1000,24,0);desc(DT_RELR,0x1000,16,0);desc(DT_RELA,0,24,1);desc(DT_RELA,0x1000,23,1);desc(DT_JMPREL,0x7ff8,24,1);desc(DT_RELR,0x1001,8,1);desc(DT_RELR,0x1000,9,1);
    puts("RELR: 3 valid walks, 10 invalid walks, 8 table descriptor cases passed");
}
'''
for cc in ('gcc','clang'):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);(p/'test.c').write_text(code)
        subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',str(root/'overlay/dm/host'),str(p/'test.c'),'-o',str(p/'test')],check=True)
        subprocess.run([str(p/'test')],check=True)
