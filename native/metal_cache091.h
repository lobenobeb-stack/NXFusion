#pragma once
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
// For trusted, unspecialized compute shaders only. Caller provides a private cache directory.
// Cache failures are nonfatal; pipeline creation failures are returned to caller.
// route: 0 = uncached, 1 = newly stored archive, 2 = verified archive hit.
#ifdef __cplusplus
extern "C" {
#endif
id<MTLComputePipelineState> fx_cached_compute091(id<MTLDevice> device, NSString* source,
    NSString* entry, NSURL* directory, unsigned* route, NSError** error);
#ifdef __cplusplus
}
#endif
