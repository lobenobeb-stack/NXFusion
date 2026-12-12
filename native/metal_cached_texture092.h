#pragma once
#import "runtime_metal.h"
// Immutable linear texture upload. Cache failures fall back to normal compute or
// exact CPU preparation. Shader source must be the trusted bundled ASTC kernel.
#ifdef __cplusplus
extern "C" {
#endif
id<MTLTexture> fx_cached_texture092(id<MTLDevice> device,id<MTLCommandQueue> queue,
    NSString* shader,NSURL* cache_dir,const uint8_t* source,size_t source_size,
    enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,
    size_t scratch_budget,BOOL srgb,unsigned max_error,BOOL enable_gpu,BOOL allow_native_bc,
    unsigned* texture_route,unsigned* cache_route,NSError** error);
#ifdef __cplusplus
}
#endif
