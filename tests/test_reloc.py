"""Compile the actual loader's relocation action and three relocation loops."""
from pathlib import Path
import subprocess, tempfile, shutil
root=Path(__file__).resolve().parents[1]
s=(root/'overlay/dm/host/loader.c').read_text()
def function(start,end):return s[s.index(start):s.index(end,s.index(start))]
code=r'''
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <setjmp.h>
#include <elf.h>
#include "fusion_symcount.h"
#include "fusion_reloc.h"
typedef struct { const char *name; uint8_t *base; size_t size; uint64_t text_end,key_page_off; unsigned nsym; const Elf64_Sym *symtab; const char *strtab; int nro,loads,alone; } module_t;
typedef struct { const Elf64_Rela *tab[2]; uint64_t n[2]; uint64_t relr,relrsz; } relocs_t;
static relocs_t testrel;
static relocs_t relocs_of(const module_t *m){(void)m;return testrel;}
static unsigned relr_apply(module_t *m,uint64_t a,uint64_t b,uint64_t c){(void)m;(void)a;(void)b;(void)c;abort();}
static jmp_buf trap;
#define die(...) do { longjmp(trap,1); } while(0)
#define LOG(...) do { if(0) printf(__VA_ARGS__); } while(0)
static module_t *module_of(void *p){(void)p;return NULL;}
static uint64_t bind_sym(module_t *m,const Elf64_Sym *s,int *other,int *weak){(void)m;(void)s;*other=*weak=0;return 0x12345678;}
static const Elf64_Sym *module_sym(module_t *m,const char *name){(void)name;return m->symtab;}
static int g_modules_mu;
static void pthread_rwlock_wrlock(int *p){(void)p;}
static void pthread_rwlock_unlock(int *p){(void)p;}
static void nro_reset_data(module_t *m){m->loads++;}
'''+function('static int fusion_write_slot(', '// Walk twice')+function('static int fusion_reloc_action(', '// ---- NRO modules')+function('static unsigned rebind(', '// Every load of an NRO')+function('void nro_load_alone(', '// Its fini has run')+r'''
static uint64_t img[8];
static Elf64_Sym syms[2]={{0},{.st_shndx=1,.st_value=0x20}};
static module_t m={.name="test",.base=(uint8_t*)img,.size=sizeof img,.key_page_off=sizeof img,.nsym=2,.symtab=syms,.strtab="",.nro=1};
static Elf64_Rela rr[4];
static void setup(unsigned type,unsigned sym,uint64_t off){memset(img,0,sizeof img);img[1]=0xabc;rr[0]=(Elf64_Rela){off,ELF64_R_INFO(sym,type),4};testrel=(relocs_t){.tab={rr,NULL},.n={1,0}};}
static void rejected(unsigned type,unsigned sym,uint64_t off,int alone){setup(type,sym,off);if(setjmp(trap)==0){if(alone)nro_load_alone(&m);else relocate(&m);assert(0);}assert(img[1]==0xabc);}
int main(void){
    unsetenv("DM_FUSION_GUEST_TLS");
    setup(0,999,UINT64_MAX);relocate(&m);assert(img[1]==0xabc);assert(rebind(&m,&m,1)==0);nro_load_alone(&m);assert(img[1]==0xabc);
    setup(1027,0,8);relocate(&m);assert(img[1]==(uint64_t)m.base+4);
    setup(257,1,8);relocate(&m);assert(img[1]==0x1234567c);
    setup(1025,1,8);relocate(&m);assert(img[1]==0x1234567c);
    setup(1026,1,8);relocate(&m);assert(img[1]==0x12345678);
    for(unsigned t=1028;t<=1031;t++)rejected(t,1,8,0);
    setenv("DM_FUSION_GUEST_TLS","1",1);
    for(unsigned t=1028;t<=1031;t++){setup(t,999,8);relocate(&m);assert(img[1]==0xabc);assert(rebind(&m,&m,1)==0);rejected(t,1,8,1);}
    rejected(12345,1,8,0);rejected(257,2,8,0);rejected(1027,0,64,0);rejected(1027,0,7,0);
    setup(1027,0,8);nro_load_alone(&m);assert(img[1]==(uint64_t)m.base+4);
    setup(257,1,8);nro_load_alone(&m);assert(img[1]==(uint64_t)m.base+0x24);
    puts("Relocation tests passed: startup, rebind, isolated NRO, NONE, relative, symbol, TLS, invalid metadata");
}
'''
for cc in ('gcc','clang'):
    if not shutil.which(cc): raise SystemExit('missing '+cc)
    with tempfile.TemporaryDirectory() as t:
        p=Path(t); (p/'test.c').write_text(code)
        subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',str(root/'overlay/dm/host'),str(p/'test.c'),'-o',str(p/'test')],check=True)
        subprocess.run([str(p/'test')],check=True)
