#import "runtime_metal.h"
#include "metal_route090.hpp"
#include "metal_fallback098.hpp"
#include <memory>
static id<MTLTexture> failure(NSError** error,NSString* reason){if(error)*error=[NSError errorWithDomain:@"NXFusion.Texture" code:1 userInfo:@{NSLocalizedDescriptionKey:reason}];return nil;}
static id<MTLTexture> fx_metal_texture_policy(id<MTLDevice> dev,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t staging_budget,BOOL srgb,BOOL allow_experimental_astc,unsigned max_error,BOOL allow_native_bc,NSError** error){
    if(error)*error=nil;
    if(!dev||![dev supportsFamily:MTLGPUFamilyApple3])return failure(error,@"Apple GPU family 3 or later required");
    fx_policy p={output_budget,staging_budget,fusion::metal_native_bc(dev.supportsBCTextureCompression,allow_native_bc)?1u:0u,allow_experimental_astc?1u:0u,srgb?1u:0u,max_error};
    fx_texture* raw=nullptr;char detail[256]={};
    int rc=fx_texture_prepare(source,source_size,format,levels,count,&p,&raw,detail,sizeof detail);
    if(rc!=FX_OK)return failure(error,[NSString stringWithUTF8String:detail]?:@"Texture preparation failed");
    std::unique_ptr<fx_texture,decltype(&fx_texture_free)> owner(raw,fx_texture_free);
    MTLPixelFormat pixel=MTLPixelFormatInvalid;
    switch(fx_texture_format(raw)){
        case FX_BC1:pixel=srgb?MTLPixelFormatBC1_RGBA_sRGB:MTLPixelFormatBC1_RGBA;break;
        case FX_BC2:pixel=srgb?MTLPixelFormatBC2_RGBA_sRGB:MTLPixelFormatBC2_RGBA;break;
        case FX_BC3:pixel=srgb?MTLPixelFormatBC3_RGBA_sRGB:MTLPixelFormatBC3_RGBA;break;
        case FX_BC4:pixel=MTLPixelFormatBC4_RUnorm;break;
        case FX_BC5:pixel=MTLPixelFormatBC5_RGUnorm;break;
        case FX_R8:pixel=MTLPixelFormatR8Unorm;break;
        case FX_RG8:pixel=MTLPixelFormatRG8Unorm;break;
        case FX_ASTC4:pixel=MTLPixelFormatASTC_4x4_LDR;break;
        case FX_RGBA8:pixel=srgb?MTLPixelFormatRGBA8Unorm_sRGB:MTLPixelFormatRGBA8Unorm;break;
    }
    if(pixel==MTLPixelFormatInvalid)return failure(error,@"Unsupported output format");
    size_t n=0,bytes=0;const auto* m=fx_texture_levels(raw,&n);const auto* data=fx_texture_bytes(raw,&bytes);
    if(!m||!n||!data||!bytes)return failure(error,@"Empty output texture");
    MTLTextureDescriptor* desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:pixel width:m[0].width height:m[0].height mipmapped:n>1];
    desc.mipmapLevelCount=n;desc.usage=MTLTextureUsageShaderRead;desc.storageMode=MTLStorageModeShared;
    id<MTLTexture> tex=[dev newTextureWithDescriptor:desc];if(!tex)return failure(error,@"Metal allocation failed");
    for(size_t i=0;i<n;i++)[tex replaceRegion:MTLRegionMake2D(0,0,m[i].width,m[i].height) mipmapLevel:i withBytes:data+m[i].offset bytesPerRow:m[i].row_pitch];
    return tex;
}

extern "C" id<MTLTexture> fx_metal_texture(id<MTLDevice> dev,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t staging_budget,BOOL srgb,BOOL allow_experimental_astc,unsigned max_error,NSError** error){
    const bool native=dev&&[dev supportsFamily:MTLGPUFamilyApple3]&&dev.supportsBCTextureCompression;
    if(native){
        id<MTLTexture> t=fx_metal_texture_policy(dev,source,source_size,format,levels,count,output_budget,staging_budget,srgb,allow_experimental_astc,max_error,YES,error);
        if(t)return t;
    }
    return fx_metal_texture_policy(dev,source,source_size,format,levels,count,output_budget,staging_budget,srgb,allow_experimental_astc,max_error,NO,error);
}

#include "gpu_texture_plan.hpp"
#include "metal_scratch093.hpp"
#include <cstring>
static id<MTLTexture> try_gpu_astc(id<MTLDevice> dev,id<MTLCommandQueue> q,id<MTLComputePipelineState> pipe,const uint8_t* src,size_t size,fx_format fmt,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,unsigned max_error){
    if(!src||!q||!pipe||q.device!=dev||pipe.device!=dev||pipe.maxTotalThreadsPerThreadgroup<1||max_error>255)return nil;
    try{
        const auto p=fusion::gpu_plan(size,fmt,levels,count,output_budget,scratch_budget);
        MTLTextureDescriptor* desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatASTC_4x4_LDR width:p.levels[0].w height:p.levels[0].h mipmapped:count>1];
        desc.mipmapLevelCount=count;desc.storageMode=MTLStorageModeShared;desc.usage=MTLTextureUsageShaderRead;
        id<MTLTexture> tex=[dev newTextureWithDescriptor:desc];if(!tex)return nil;
        // Reuse one validated scratch set after each synchronous GPU completion.
        fusion::MetalScratch093 scratch;
        for(const auto& m:p.levels)scratch.include(m.input_bytes,m.astc_bytes,m.error_bytes);
        scratch.checked_total(scratch_budget,dev.maxBufferLength);
        id<MTLBuffer> input=[dev newBufferWithLength:scratch.input options:MTLResourceStorageModeShared];
        id<MTLBuffer> output=[dev newBufferWithLength:scratch.output options:MTLResourceStorageModeShared];
        id<MTLBuffer> errors=[dev newBufferWithLength:scratch.errors options:MTLResourceStorageModeShared];
        if(!input||!output||!errors)return nil;
        // Do not expose the texture until every level has passed the error limit.
        for(size_t i=0;i<count;i++){@autoreleasepool{
            const auto& m=p.levels[i];
            auto* dst=static_cast<uint8_t*>(input.contents);
            if(!dst||!output.contents||!errors.contents)return nil;
            for(size_t y=0;y<m.rows;y++)std::memcpy(dst+y*m.source_row,src+m.source_offset+y*m.source_pitch,m.source_row);
            std::memset(errors.contents,0xff,m.error_bytes);
            uint32_t dims[2]={m.w,m.h},format=static_cast<uint32_t>(fmt);
            id<MTLCommandBuffer> cmd=[q commandBuffer];if(!cmd)return nil;
            id<MTLComputeCommandEncoder> enc=[cmd computeCommandEncoder];if(!enc)return nil;
            [enc setComputePipelineState:pipe];[enc setBuffer:input offset:0 atIndex:0];[enc setBuffer:output offset:0 atIndex:1];[enc setBuffer:errors offset:0 atIndex:2];
            [enc setBytes:dims length:sizeof(dims) atIndex:3];[enc setBytes:&format length:sizeof(format) atIndex:4];
            NSUInteger tw=MIN(pipe.maxTotalThreadsPerThreadgroup,pipe.threadExecutionWidth);if(!tw){[enc endEncoding];return nil;}
            [enc dispatchThreads:MTLSizeMake((m.w+3)/4,(m.h+3)/4,1) threadsPerThreadgroup:MTLSizeMake(tw,1,1)];
            [enc endEncoding];[cmd commit];[cmd waitUntilCompleted];if(cmd.status!=MTLCommandBufferStatusCompleted)return nil;
            auto* flags=static_cast<const uint32_t*>(errors.contents);
            for(size_t j=0;j<m.error_bytes/sizeof(uint32_t);j++)if(flags[j]>max_error)return nil;
            [tex replaceRegion:MTLRegionMake2D(0,0,m.w,m.h) mipmapLevel:i withBytes:output.contents bytesPerRow:((m.w+3)/4)*16];
        }}
        return tex;
    }catch(const std::exception&){return nil;}
}
extern "C" id<MTLTexture> fx_metal_texture_gpu_policy(id<MTLDevice> dev,id<MTLCommandQueue> q,id<MTLComputePipelineState> pipe,const uint8_t* src,size_t size,fx_format fmt,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,BOOL srgb,unsigned max_error,BOOL enable_gpu,BOOL allow_native_bc,unsigned* route,NSError** error){
    if(route)*route=0;if(error)*error=nil;
    const bool apple=dev&&[dev supportsFamily:MTLGPUFamilyApple3];
    const bool native=apple&&fusion::metal_native_bc(dev.supportsBCTextureCompression,allow_native_bc);
    const bool gpu=apple&&q&&pipe&&fusion::metal_try_astc(enable_gpu,false,srgb,fmt>=FX_BC1&&fmt<=FX_BC3);
    id<MTLTexture> t=nil;
    const auto selected=fusion::texture_fallback098(native,gpu,
        [&]{t=fx_metal_texture_policy(dev,src,size,fmt,levels,count,output_budget,scratch_budget,srgb,NO,max_error,YES,error);return t!=nil;},
        [&]{t=try_gpu_astc(dev,q,pipe,src,size,fmt,levels,count,output_budget,scratch_budget,max_error);return t!=nil;},
        [&]{t=fx_metal_texture_policy(dev,src,size,fmt,levels,count,output_budget,scratch_budget,srgb,NO,max_error,NO,error);return t!=nil;});
    if(t){if(error)*error=nil;if(route)*route=selected==fusion::TextureRoute098::gpu_astc?2u:1u;}
    return t;
}

extern "C" id<MTLTexture> fx_metal_texture_gpu(id<MTLDevice> dev,id<MTLCommandQueue> q,id<MTLComputePipelineState> pipe,const uint8_t* src,size_t size,fx_format fmt,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,BOOL srgb,unsigned max_error,BOOL enable_gpu,unsigned* route,NSError** error){
    return fx_metal_texture_gpu_policy(dev,q,pipe,src,size,fmt,levels,count,output_budget,scratch_budget,srgb,max_error,enable_gpu,YES,route,error);
}
