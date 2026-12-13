#pragma once
/* Objective-C / Objective-C++ renderer-facing interface. Caller owns its
 * command ordering and descriptor lifetime; returns a read-only 2D texture. */
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "runtime_texture.h"
#ifdef __cplusplus
extern "C" {
#endif
id<MTLTexture> fx_metal_texture(id<MTLDevice> device,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t staging_budget,BOOL srgb,BOOL allow_experimental_astc,unsigned max_error,NSError** error);
/* Opt-in GPU path for immutable linear BC1-3, non-sRGB only. Supply the
 * fusion_bc_astc_fast pipeline compiled from the bundled trusted shader.
 * Native BC wins when available. A failed/rejected GPU path returns exact CPU
 * fallback, subject to output_budget. route: 0 failure, 1 native/CPU, 2 GPU.
 * Synchronous; use outside active render encoding, not on the UI thread. */
id<MTLTexture> fx_metal_texture_gpu(id<MTLDevice> device,id<MTLCommandQueue> queue,id<MTLComputePipelineState> pipeline,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,BOOL srgb,unsigned max_error,BOOL enable_gpu,unsigned* route,NSError** error);
/* Explicit policy: NO disables native BC even on capable hardware.
 * Existing entry points retain automatic capability selection. */
id<MTLTexture> fx_metal_texture_gpu_policy(id<MTLDevice> device,id<MTLCommandQueue> queue,id<MTLComputePipelineState> pipeline,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,BOOL srgb,unsigned max_error,BOOL enable_gpu,BOOL allow_native_bc,unsigned* route,NSError** error);
#ifdef __cplusplus
}
#endif

#ifdef __cplusplus
#include "nvn_texture.hpp"
// Immutable 2D BC1-5 only. The scratch budget covers the linearized mip chain
// and any GPU conversion buffers together. Native and CPU routes remain available.
namespace fusion {
id<MTLTexture> metal_nvn_texture(id<MTLDevice> device, id<MTLCommandQueue> queue,
    id<MTLComputePipelineState> pipeline, const uint8_t* source, size_t size,
    GobOrder order, fx_format format, const TiledMip* levels, size_t count,
    size_t output_budget, size_t scratch_budget, BOOL srgb, unsigned max_error,
    BOOL enable_gpu, BOOL allow_native_bc, unsigned* route, NSError** error);
}
#endif
