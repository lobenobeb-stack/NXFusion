#ifndef FUSION_RELOC_H
#define FUSION_RELOC_H
/* NXFusion classification using AArch64 ELF relocation numbers. */
enum { FUSION_RELOC_NONE, FUSION_RELOC_RELATIVE, FUSION_RELOC_SYMBOL, FUSION_RELOC_TLS, FUSION_RELOC_UNKNOWN };
static inline int fusion_reloc_kind(unsigned t) {
    switch(t) {
        case 0: return FUSION_RELOC_NONE;
        case 1027: return FUSION_RELOC_RELATIVE;
        case 257: case 1025: case 1026: return FUSION_RELOC_SYMBOL;
        case 1028: case 1029: case 1030: case 1031: return FUSION_RELOC_TLS;
        default: return FUSION_RELOC_UNKNOWN;
    }
}
#endif
