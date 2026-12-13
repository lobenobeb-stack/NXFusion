#pragma once
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
// For trusted, unspecialized compute shaders only. Caller provides a private cache directory.
// Cache failures are nonfatal; pipeline creation failures are returned to caller.
// route: 0 = uncached, 1 = newly stored archive, 2 = verified archive hit, 3 = resident hit.
#ifdef __cplusplus
extern "C" {
#endif
id<MTLComputePipelineState> fx_cached_compute091(id<MTLDevice> device, NSString* source,
    NSString* entry, NSURL* directory, unsigned* route, NSError** error);
// Releases resident pipelines without invalidating existing command buffers.
void fx_clear_compute_cache(void);
#ifdef __cplusplus
}
#endif
