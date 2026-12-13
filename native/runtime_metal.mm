#import "runtime_metal.h"
#include "metal_route090.hpp"
#include "nvn_stream.hpp"
#include "metal_fallback098.hpp"
#include <memory>
static id<MTLTexture> failure(NSError** error,NSString* reason){if(error)*error=[NSError errorWithDomain:@"NXFusion.Texture" code:1 userInfo:@{NSLocalizedDescriptionKey:reason}];return nil;}
// NXFusion legacy memory path: decode strips only, retain a single final texture.
#include "legacy_strip_plan.hpp"
static id<MTLTexture> fx_metal_exact_strips(id<MTLDevice> dev,const uint8_t* source,size_t source_size,fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,BOOL srgb,unsigned max_error,NSError** error){
    if(!source||max_error>255)return failure(error,@"Invalid texture source or policy");
    size_t block_bytes=0,bpp=0;MTLPixelFormat pixel=MTLPixelFormatInvalid;fx_format decoded=FX_RGBA8;
    switch(format){
        case FX_BC1:block_bytes=8;bpp=4;break;
        case FX_BC2:case FX_BC3:block_bytes=16;bpp=4;break;
        case FX_BC4:block_bytes=8;bpp=1;decoded=FX_R8;pixel=MTLPixelFormatR8Unorm;break;
        case FX_BC5:block_bytes=16;bpp=2;decoded=FX_RG8;pixel=MTLPixelFormatRG8Unorm;break;
        default:return failure(error,@"Unsupported compressed input format");
    }
    if(bpp==4)pixel=srgb?MTLPixelFormatRGBA8Unorm_sRGB:MTLPixelFormatRGBA8Unorm;
    else if(srgb)return failure(error,@"BC4/BC5 do not have sRGB formats");
    try {
        const auto p=fusion::legacy_strip_plan(levels,count,source_size,output_budget,block_bytes,bpp);
        MTLTextureDescriptor* desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:pixel width:p.mip[0].width height:p.mip[0].height mipmapped:count>1];
        desc.mipmapLevelCount=count;desc.usage=MTLTextureUsageShaderRead;desc.storageMode=MTLStorageModeShared;
        id<MTLTexture> tex=[dev newTextureWithDescriptor:desc];if(!tex)return failure(error,@"Metal allocation failed");
        for(size_t i=0;i<count;i++){
            const auto& m=p.mip[i];
            for(uint32_t y=0;y<m.height;y+=fusion::strip_rows){@autoreleasepool{
                const auto strip=fusion::legacy_strip_at(p,i,y);
                const fx_input_level in={m.width,strip.height,strip.offset,strip.pitch};
                const fx_policy policy={strip.bytes,0,0,0,srgb?1u:0u,max_error};
                fx_texture* raw=nullptr;char detail[256]={};
                int rc=fx_texture_prepare(source,source_size,format,&in,1,&policy,&raw,detail,sizeof detail);
                if(rc!=FX_OK)return failure(error,[NSString stringWithUTF8String:detail]?:@"Strip decode failed");
                std::unique_ptr<fx_texture,decltype(&fx_texture_free)> owner(raw,fx_texture_free);
                size_t bytes=0,n=0;auto data=fx_texture_bytes(raw,&bytes);auto out=fx_texture_levels(raw,&n);
                if(!data||!out||n!=1||bytes!=strip.bytes||fx_texture_format(raw)!=decoded||out[0].offset!=0||out[0].width!=m.width||out[0].height!=strip.height||out[0].row_pitch!=size_t(m.width)*bpp||out[0].bytes!=strip.bytes)
                    return failure(error,@"Unexpected strip output layout");
                [tex replaceRegion:MTLRegionMake2D(0,y,m.width,strip.height) mipmapLevel:i withBytes:data bytesPerRow:out[0].row_pitch];
            }}
        }
        return tex;
    }catch(const std::exception& e){return failure(error,[NSString stringWithUTF8String:e.what()]?:@"Invalid strip plan");}
}

static MTLPixelFormat storage_format(fx_format format, BOOL srgb) {
    MTLPixelFormat pixel=MTLPixelFormatInvalid;
    switch(format){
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
    return pixel;
}

static id<MTLTexture> fx_metal_texture_policy(id<MTLDevice> dev,const uint8_t* source,size_t source_size,enum fx_format format,const fx_input_level* levels,size_t count,size_t output_budget,size_t staging_budget,BOOL srgb,BOOL allow_experimental_astc,unsigned max_error,BOOL allow_native_bc,NSError** error){
    if(error)*error=nil;
    if(!dev||![dev supportsFamily:MTLGPUFamilyApple3])return failure(error,@"Apple GPU family 3 or later required");
    if(!fusion::metal_native_bc(dev.supportsBCTextureCompression,allow_native_bc)&&!allow_experimental_astc)
        return fx_metal_exact_strips(dev,source,source_size,format,levels,count,output_budget,srgb,max_error,error);
    fx_policy p={output_budget,staging_budget,fusion::metal_native_bc(dev.supportsBCTextureCompression,allow_native_bc)?1u:0u,allow_experimental_astc?1u:0u,srgb?1u:0u,max_error};
    fx_texture* raw=nullptr;char detail[256]={};
    int rc=fx_texture_prepare(source,source_size,format,levels,count,&p,&raw,detail,sizeof detail);
    if(rc!=FX_OK)return failure(error,[NSString stringWithUTF8String:detail]?:@"Texture preparation failed");
    std::unique_ptr<fx_texture,decltype(&fx_texture_free)> owner(raw,fx_texture_free);
    const auto pixel = storage_format(fx_texture_format(raw), srgb);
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

#include "gpu_strip_plan.hpp"
#include "metal_bc_dispatch.h"
static id<MTLTexture> try_gpu_astc(id<MTLDevice> dev,id<MTLCommandQueue> q,id<MTLComputePipelineState> pipe,const uint8_t* src,size_t size,fx_format fmt,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget,unsigned max_error){
    if(!src||!q||!pipe||q.device!=dev||pipe.device!=dev||pipe.maxTotalThreadsPerThreadgroup<1||max_error>255)return nil;
    try{
        const auto plan = fusion::gpu_strip_plan(size, fmt, levels, count, output_budget,
                                                 scratch_budget, dev.maxBufferLength);
        const auto& p = plan.chain;
        MTLTextureDescriptor* desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatASTC_4x4_LDR width:p.levels[0].w height:p.levels[0].h mipmapped:count>1];
        desc.mipmapLevelCount=count;desc.storageMode=MTLStorageModeShared;desc.usage=MTLTextureUsageShaderRead;
        id<MTLTexture> tex=[dev newTextureWithDescriptor:desc];if(!tex)return nil;
        // Disjoint strip windows share the same bounded scratch allocation.
        const auto& scratch = plan.scratch;
        id<MTLBuffer> input=[dev newBufferWithLength:scratch.input options:MTLResourceStorageModeShared];
        id<MTLBuffer> output=[dev newBufferWithLength:scratch.output options:MTLResourceStorageModeShared];
        id<MTLBuffer> errors=[dev newBufferWithLength:scratch.errors options:MTLResourceStorageModeShared];
        if(!input||!output||!errors)return nil;
        // Do not expose the texture until every level has passed the error limit.
        for (size_t i = 0; i < count; ++i) {
            const auto& m = p.levels[i];
            const auto& strip = plan.strips[i];
            if (!fusion_bc_stream(q, pipe, input, output, errors, strip, m.w, m.h,
                                  static_cast<uint32_t>(fmt), src + m.source_offset, m.source_pitch,
                                  max_error, 0, nullptr, ^(const uint8_t* data, size_t first, size_t rows) {
                    const size_t y = first * 4;
                    const size_t height = std::min<size_t>(rows * 4, m.h - y);
                    [tex replaceRegion:MTLRegionMake2D(0, y, m.w, height) mipmapLevel:i
                             withBytes:data bytesPerRow:strip.output_row];
                })) return nil;
        }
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

id<MTLTexture> fusion::metal_nvn_texture(id<MTLDevice> device, id<MTLCommandQueue> queue,
    id<MTLComputePipelineState> pipeline, const uint8_t* source, size_t size,
    GobOrder order, fx_format format, const TiledMip* levels, size_t count,
    size_t output_budget, size_t scratch_budget, BOOL srgb, unsigned max_error,
    BOOL enable_gpu, BOOL allow_native_bc, unsigned* route, NSError** error) {
    if (route) *route = 0;
    if (error) *error = nil;
    if (!device || ![device supportsFamily:MTLGPUFamilyApple3] || !source ||
        !output_budget || max_error > 255 || (srgb && (format == FX_BC4 || format == FX_BC5)))
        return failure(error, @"Invalid NVN texture policy");
    try {
        auto stream = [&](bool compressed) -> id<MTLTexture> {
            const NVNStream plan(size, order, format, levels, count, compressed,
                                 output_budget, scratch_budget);
            const auto storage = compressed ? format :
                format == FX_BC4 ? FX_R8 : format == FX_BC5 ? FX_RG8 : FX_RGBA8;
            MTLTextureDescriptor* desc = [MTLTextureDescriptor
                texture2DDescriptorWithPixelFormat:storage_format(storage, srgb)
                width:levels[0].width height:levels[0].height mipmapped:count>1];
            desc.mipmapLevelCount = count;
            desc.storageMode = MTLStorageModeShared;
            desc.usage = MTLTextureUsageShaderRead;
            id<MTLTexture> texture = [device newTextureWithDescriptor:desc];
            if (!texture) return nil;
            plan.upload(source, size, [&](size_t mip, size_t y, size_t width, size_t height,
                                          const uint8_t* bytes, size_t pitch) {
                [texture replaceRegion:MTLRegionMake2D(0, y, width, height) mipmapLevel:mip
                             withBytes:bytes bytesPerRow:pitch];
            });
            return texture;
        };
        id<MTLTexture> texture = nil;
        if (metal_native_bc(device.supportsBCTextureCompression, allow_native_bc)) {
            try { texture = stream(true); }
            catch (const std::length_error&) { /* The decoded tail may be smaller than one block. */ }
        }
        if (!texture && queue && pipeline &&
            metal_try_astc(enable_gpu, false, srgb, format >= FX_BC1 && format <= FX_BC3)) {
            try {
                const auto image = unpack_nvn(source, size, order, format, levels, count, scratch_budget);
                texture = try_gpu_astc(device, queue, pipeline, image.bytes.data(), image.bytes.size(),
                    format, image.levels.data(), count, output_budget,
                    scratch_budget-image.bytes.size(), max_error);
                if (texture) {
                    if (route) *route = 2;
                    return texture;
                }
            } catch (const std::length_error&) { /* A complete linear chain need not fit. */ }
              catch (const std::bad_alloc&) { /* Retry with the smaller strip buffer. */ }
        }
        if (!texture) texture = stream(false);
        if (!texture) return failure(error, @"Metal texture allocation failed");
        if (route) *route = 1;
        return texture;
    } catch (const std::exception& e) {
        return failure(error, [NSString stringWithUTF8String:e.what()] ?: @"NVN texture preparation failed");
    }
}
