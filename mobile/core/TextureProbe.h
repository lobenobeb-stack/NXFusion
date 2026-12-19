#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint64_t nx_headroom(void);
int nx_texture_probe(void);
void nx_purge_pipelines(void);
#ifdef __cplusplus
}
#endif
