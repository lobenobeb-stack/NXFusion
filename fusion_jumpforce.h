#ifndef FUSION_JUMPFORCE_H
#define FUSION_JUMPFORCE_H
/* Read-only diagnosis for the exact Jump Force 1.04 main build. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define FUSION_JF_BUILD "7fc5c47a62eec0ec898bb21b77f97ed3"
#define FUSION_JF_PC UINT64_C(0x27831e0)
#define FUSION_JF_SLOT UINT64_C(0x5d5da50)
#define FUSION_JF_GLOBAL UINT64_C(0x788b748)
#define FUSION_JF_FIELD UINT64_C(0x11b0)
typedef int (*fusion_jf_read)(uint64_t, int64_t, uint64_t *);
static inline int fusion_jf_build(const char *name, const char *id) {
    return name && id && !strcmp(name,"main") && !strcmp(id,FUSION_JF_BUILD);
}
static inline int fusion_jf_match(const char *name, const char *id, uint64_t pc, uint64_t fault, uint64_t x0) {
    return fusion_jf_build(name,id) && pc==FUSION_JF_PC && fault==0 && x0==0;
}
static inline const char *fusion_jf_diagnose(uint64_t base, uint64_t span, uint64_t original, uint64_t data, uint64_t delta, unsigned seen, fusion_jf_read read_word) {
    if (seen != 3 || !original || (original & 0xfff) || delta > 0x3000 || (delta & 0xfff) || original > UINT64_MAX-delta || original+delta != data) return "layout-unverified";
    uint64_t slot_off=FUSION_JF_SLOT+(FUSION_JF_SLOT>=original?delta:0);
    uint64_t global_off=FUSION_JF_GLOBAL+(FUSION_JF_GLOBAL>=original?delta:0);
    if (!read_word || !base || span<8 || slot_off>span-8 || global_off>span-8 || base>UINT64_MAX-span) return "module-range-invalid";
    uint64_t slot=0, object=0, field=0;
    if (!read_word(base,(int64_t)slot_off,&slot)) return "slot-unreadable";
    if (slot!=base+global_off) return "slot-relocation-mismatch";
    if (!read_word(slot,0,&object)) return "global-unreadable";
    if (!object) return "global-object-null";
    if ((object&7) || object>UINT64_MAX-FUSION_JF_FIELD-7) return "object-pointer-invalid";
    if (!read_word(object,FUSION_JF_FIELD,&field)) return "dependency-unreadable";
    return field?"dependency-nonnull":"dependency-null";
}
#endif
