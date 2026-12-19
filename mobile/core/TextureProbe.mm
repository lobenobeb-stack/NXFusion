#include <os/proc.h>
#import <Metal/Metal.h>
#import "TextureProbe.h"
#include "metal_cache091.h"
#include "linear_texture.hpp"
#include "astc_fast.hpp"
#include <cstring>

namespace fusion {
id<MTLTexture> uploadLinear(id<MTLDevice> device, LinearImage image, const uint8_t* data,
                            size_t length, size_t budget) {
    using F = LinearFormat;
    const auto plan = linear_plan(image, length, budget);
    if (!device || !data || ![device supportsFamily:MTLGPUFamilyApple3]) return nil;
    if ((image.format == F::bc6Signed || image.format == F::bc6Unsigned || image.format == F::bc7)
        && !device.supportsBCTextureCompression) return nil;
    MTLTextureDescriptor *desc = [MTLTextureDescriptor new];
    switch (image.format) {
        case F::astc4: desc.pixelFormat = image.srgb ? MTLPixelFormatASTC_4x4_sRGB : MTLPixelFormatASTC_4x4_LDR; break;
        case F::rgba8: desc.pixelFormat = image.srgb ? MTLPixelFormatRGBA8Unorm_sRGB : MTLPixelFormatRGBA8Unorm; break;
        case F::bc6Unsigned: desc.pixelFormat = MTLPixelFormatBC6H_RGBUfloat; break;
        case F::bc6Signed: desc.pixelFormat = MTLPixelFormatBC6H_RGBFloat; break;
        case F::bc7: desc.pixelFormat = image.srgb ? MTLPixelFormatBC7_RGBAUnorm_sRGB : MTLPixelFormatBC7_RGBAUnorm; break;
        case F::depth32: desc.pixelFormat = MTLPixelFormatDepth32Float; break;
    }
    desc.textureType = image.cube ? MTLTextureTypeCube :
                       image.slices == 1 ? MTLTextureType2D : MTLTextureType2DArray;
    desc.width = image.width; desc.height = image.height;
    desc.arrayLength = image.cube ? 1 : image.slices;
    desc.mipmapLevelCount = image.levels;
    desc.usage = MTLTextureUsageShaderRead;
    desc.storageMode = MTLStorageModeShared;
    const auto required = [device heapTextureSizeAndAlignWithDescriptor:desc].size;
    if (!required || required > budget) return nil;
    id<MTLTexture> texture = [device newTextureWithDescriptor:desc];
    if (!texture) return nil;
    for (const auto& l : plan)
        [texture replaceRegion:MTLRegionMake2D(0,0,l.width,l.height) mipmapLevel:l.mip slice:l.slice
                      withBytes:data+l.offset bytesPerRow:l.row bytesPerImage:l.bytes];
    return texture;
}
}

void nx_purge_pipelines(void) { fx_clear_compute_cache(); }

// Exercise the actual hardware decoder and both array slices. Run off the main thread.
int nx_texture_probe(void) {
    @autoreleasepool {
        try {
            id<MTLDevice> device = MTLCreateSystemDefaultDevice();
            if (!device || ![device supportsFamily:MTLGPUFamilyApple3]) return 1;
            uint8_t packed[32], reference[128];
            for (unsigned i = 0; i < 2; ++i) {
                const uint8_t bc[8] = {0,248,224,7,uint8_t(i?0x55:0),0x44,0x11,0x55};
                auto colors = fusion::decode_block(bc, fusion::BC::bc1);
                const auto encoded = fusion::encode_fast(colors);
                if (encoded.max_error) return 2;
                std::memcpy(packed+i*16, encoded.bytes.data(), 16);
                std::memcpy(reference+i*64, colors.data(), 64);
            }
            auto texture = fusion::uploadLinear(device, {fusion::LinearFormat::astc4,4,4,1,2,false,false},
                                                packed, sizeof packed, 1024*1024);
            if (!texture) return 3;
            auto url = [NSBundle.mainBundle URLForResource:@"Probe" withExtension:@"metal"];
            if (!url) return 4;
            NSString *source = [NSString stringWithContentsOfURL:url encoding:NSUTF8StringEncoding error:nullptr];
            NSURL *caches = [NSFileManager.defaultManager URLsForDirectory:NSCachesDirectory inDomains:NSUserDomainMask].firstObject;
            auto pipeline = fx_cached_compute091(device, source, @"nx_sample",
                             [caches URLByAppendingPathComponent:@"NXShaders"], nullptr, nullptr);
            if (!pipeline || pipeline.maxTotalThreadsPerThreadgroup < 16) return 4;
            auto result = [device newBufferWithLength:sizeof reference options:MTLResourceStorageModeShared];
            auto queue = [device newCommandQueue];
            auto command = [queue commandBuffer];
            auto compute = [command computeCommandEncoder];
            if (!result || !compute) return 5;
            [compute setComputePipelineState:pipeline];
            [compute setTexture:texture atIndex:0];
            [compute setBuffer:result offset:0 atIndex:0];
            [compute dispatchThreadgroups:MTLSizeMake(1,1,2) threadsPerThreadgroup:MTLSizeMake(4,4,1)];
            [compute endEncoding];
            [command commit];
            [command waitUntilCompleted];
            if (command.status != MTLCommandBufferStatusCompleted) return 5;
            return std::memcmp(reference,result.contents,sizeof reference) == 0 ? 0 : 6;
        } catch (const std::exception&) { return 7; }
    }
}
uint64_t nx_headroom(void) { return os_proc_available_memory(); }
