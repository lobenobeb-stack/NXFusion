#import "metal_cached_texture092.h"
#import "metal_cache091.h"
#include "metal_route090.hpp"
extern "C" id<MTLTexture> fx_cached_texture092(id<MTLDevice> dev,id<MTLCommandQueue> q,
    NSString* shader,NSURL* dir,const uint8_t* src,size_t size,fx_format fmt,
    const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,
    BOOL srgb,unsigned max_error,BOOL enable_gpu,BOOL allow_native_bc,
    unsigned* texture_route,unsigned* cache_route,NSError** error){
    if(cache_route)*cache_route=0;
    // Avoid compiling a shader for the native BC or exact CPU-only routes.
    id<MTLComputePipelineState> pipeline=nil;
    if(dev&&q&&q.device==dev&&scratch_budget&&[dev supportsFamily:MTLGPUFamilyApple3]&&
       fusion::metal_try_astc(enable_gpu,fusion::metal_native_bc(dev.supportsBCTextureCompression,allow_native_bc),
                              srgb,fmt>=FX_BC1&&fmt<=FX_BC3)){
        // Cache/pipeline errors must not leak into a successful CPU fallback.
        pipeline=fx_cached_compute091(dev,shader,@"fusion_bc_astc_fast",dir,cache_route,nullptr);
    }
    return fx_metal_texture_gpu_policy(dev,q,pipeline,src,size,fmt,levels,count,output_budget,
        scratch_budget,srgb,max_error,enable_gpu&&pipeline!=nil,allow_native_bc,texture_route,error);
}
