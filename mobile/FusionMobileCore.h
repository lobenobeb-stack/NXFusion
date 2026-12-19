#ifndef NXFUSION_MOBILE_CORE_H
#define NXFUSION_MOBILE_CORE_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Bit 0: original guest kernel event test. Bit 1: original texture fallback. */
uint32_t nxfusion_mobile_core_test(void);
int nxfusion_background(const uint8_t* source, size_t size, uint8_t* rgba, size_t capacity);
#ifdef __cplusplus
}
#endif
#endif
