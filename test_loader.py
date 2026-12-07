"""Compile the actual changed parse_dynamic and build_symhash functions with a synthetic module."""
from pathlib import Path
import subprocess, tempfile, shutil
root = Path(__file__).resolve().parents[1]
source = (root/'overlay/dm/host/loader.c').read_text()
a = source.index('static void build_symhash(module_t *m);')
b = source.index('static unsigned long g_symchk_n', a)
code = r'''
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <assert.h>
#include <stdarg.h>
#include <string.h>
#include <setjmp.h>
#include "fusion_symcount.h"
typedef struct { uint32_t st_name; uint8_t st_info, st_other; uint16_t st_shndx; uint64_t st_value, st_size; } Elf64_Sym;
typedef struct { int64_t d_tag; union { uint64_t d_val,d_ptr; } d_un; } Elf64_Dyn;
enum { DT_INIT=12, DT_FINI=13, DT_INIT_ARRAY=25, DT_INIT_ARRAYSZ=27, DT_SYMTAB=6, DT_STRTAB=5 };
typedef struct { uint8_t *base; const char *name; size_t guest_size,size; uint64_t key_page_off,init,fini,init_array,init_arraysz; const Elf64_Dyn *dyn; const Elf64_Sym *symtab; const char *strtab; unsigned nsym; uint32_t *symh; unsigned symh_mask; } module_t;
static jmp_buf trap;
static void die(const char *fmt, ...) { (void)fmt; longjmp(trap,1); }
''' + source[a:b] + r'''
static void run(int has_hash, int reversed, int invalid) {
    _Alignas(8) uint8_t image[4096]={0};
    *(uint32_t *)(image+4)=32; memcpy(image+32,"MOD0",4); *(int32_t *)(image+36)=96; *(int32_t *)(image+44)=4096-32;
    Elf64_Dyn *d=(void *)(image+128);
    d[0]=(Elf64_Dyn){DT_SYMTAB,{reversed?768:512}};
    d[1]=(Elf64_Dyn){DT_STRTAB,{reversed?512:(has_hash?1024:584)}};
    if(has_hash) d[2]=(Elf64_Dyn){4,{256}};
    *(uint32_t *)(image+256)=2; *(uint32_t *)(image+260)=invalid?UINT32_MAX:3;
    Elf64_Sym *sy=(void *)(image+d[0].d_un.d_ptr); sy[1].st_name=1; sy[1].st_shndx=1; sy[2].st_name=5; sy[2].st_shndx=1;
    memcpy(image+d[1].d_un.d_ptr,"\0one\0two\0",9);
    module_t m={.base=image,.name="synthetic",.size=sizeof image,.key_page_off=sizeof image};
    if(setjmp(trap)){assert(invalid);return;}
    parse_dynamic(&m); assert(!invalid); assert(m.nsym==3); assert(m.symh_mask==15);
    assert(module_sym_linear(&m,"two")==&sy[2]); assert(module_sym_linear(&m,"absent")==NULL); free(m.symh);
}
// Bounds regressions in the actual parser; no game inputs.
static void bounds(int scenario) {
    _Alignas(8) uint8_t image[512]={0};
    *(uint32_t *)(image+4)=32; memcpy(image+32,"MOD0",4); *(int32_t *)(image+36)=32;
    Elf64_Dyn *d=(void *)(image+64);
    d[0]=(Elf64_Dyn){DT_SYMTAB,{192}};
    d[1]=(Elf64_Dyn){DT_STRTAB,{240}};
    d[2]=(Elf64_Dyn){10,{9}}; // DT_STRSZ
    d[3]=(Elf64_Dyn){11,{24}}; // DT_SYMENT
    Elf64_Sym *sy=(void *)(image+192); sy[1].st_name=1; sy[1].st_shndx=1;
    memcpy(image+240,"\0one\0two\0",9);
    module_t m={.base=image,.name="bounds",.size=sizeof image,.key_page_off=sizeof image};
    switch(scenario) {
    case 0: break; // valid explicit string size
    case 1: m.key_page_off=513; break;
    case 2: m.key_page_off=7; break;
    case 3: *(uint32_t *)(image+4)=UINT32_MAX; break;
    case 4: *(uint32_t *)(image+4)=504; break;
    case 5: *(int32_t *)(image+36)=-40; break;
    case 6: *(int32_t *)(image+36)=INT32_MAX; break;
    case 7: *(int32_t *)(image+36)=33; break;
    case 8: *(int32_t *)(image+36)=472; break; // incomplete dynamic entry
    case 9: for(unsigned i=0;i<28;i++) d[i].d_tag=1; break; // no terminator
    case 10: d[0].d_un.d_ptr=193; break;
    case 11: d[2].d_un.d_val=0; break;
    case 12: d[2].d_un.d_val=UINT64_MAX; break;
    case 13: d[3].d_un.d_val=8; break;
    case 14: sy[1].st_name=9; break;
    case 15: sy[1].st_name=5; memset(image+245,'x',4); break; // no NUL after name
    case 16: sy[1].st_name=UINT32_MAX; sy[1].st_shndx=0; break; // undefined names too
    case 17: d[2].d_tag=1; break; // valid legacy missing STRSZ
    case 18: d[2].d_un.d_val=5; break; // valid table shorter than mapping
    }
    int valid=scenario==0 || scenario==17 || scenario==18;
    if(setjmp(trap)){assert(!valid);return;}
    parse_dynamic(&m);assert(valid); assert(m.nsym==2); assert(module_sym_linear(&m,"one")==&sy[1]); free(m.symh);
}
int main(void){run(1,0,0);run(1,1,0);run(0,0,0);run(1,0,1);for(int i=0;i<19;i++)bounds(i);puts("23 actual loader parser scenarios passed (19 new bounds cases)");}
'''
for cc in ('gcc','clang'):
    if not shutil.which(cc): raise SystemExit(f'missing compiler: {cc}')
    with tempfile.TemporaryDirectory() as tmp:
        c=Path(tmp)/'parser.c';c.write_text(code)
        out=Path(tmp)/'parser';subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',str(root/'overlay/dm/host'),str(c),'-o',str(out)],check=True);subprocess.run([str(out)],check=True)
