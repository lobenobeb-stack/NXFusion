#ifndef FUSION_RUNTIME_TEXTURE_H
#define FUSION_RUNTIME_TEXTURE_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* ABI v1 (additive BC4/5 UNORM support): immutable, already deswizzled 2D texture. No arrays, sparse,
 * render targets, writable images, compressed views, or guest layout guessing. */
enum fx_format { FX_BC1=1, FX_BC2=2, FX_BC3=3, FX_ASTC4=4, FX_RGBA8=5, FX_BC4=6, FX_BC5=7, FX_R8=8, FX_RG8=9 };
enum fx_result { FX_OK=0, FX_INVALID=1, FX_BUDGET=2, FX_INTERNAL=3 };
typedef struct fx_input_level { uint32_t width,height; size_t offset,row_pitch; } fx_input_level;
typedef struct fx_output_level { uint32_t width,height; size_t offset,row_pitch,bytes; } fx_output_level;
/* staging_budget is retained for ABI compatibility; the current CPU path uses
 * fixed per-block scratch instead of a full compressed staging allocation. */
typedef struct fx_policy { size_t output_budget,staging_budget; uint32_t native_bc,allow_experimental_astc,srgb,max_error; } fx_policy;
typedef struct fx_texture fx_texture;
/* out must be non-null; on error *out is NULL. Returned storage is owned by
 * handle until fx_texture_free. Error text is optional, truncated and NUL terminated. */
int fx_texture_prepare(const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,const fx_policy* policy,fx_texture** out,char* error,size_t error_size);
/* Additive API: 0 = automatic (up to four), 1 = serial, 2..8 = worker limit.
 * Parallelism applies to large CPU pixel-fallback levels only. */
int fx_texture_prepare_workers(const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,const fx_policy* policy,unsigned workers,fx_texture** out,char* error,size_t error_size);
enum fx_format fx_texture_format(const fx_texture* t);
uint32_t fx_texture_srgb(const fx_texture* t);
const uint8_t* fx_texture_bytes(const fx_texture* t,size_t* size);
const fx_output_level* fx_texture_levels(const fx_texture* t,size_t* count);
void fx_texture_free(fx_texture* t);
#ifdef __cplusplus
}
#endif
#endif
