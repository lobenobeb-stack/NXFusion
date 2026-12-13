#import "nvn_color.h"

namespace {
BOOL reject(NSError** error, NSString* reason) {
    if (error) *error = [NSError errorWithDomain:@"NXFusion.ColorPass" code:1
                                       userInfo:@{NSLocalizedDescriptionKey: reason}];
    return NO;
}
bool supported(MTLPixelFormat format) {
    switch (format) {
        case MTLPixelFormatRGBA8Unorm: case MTLPixelFormatRGBA8Unorm_sRGB:
        case MTLPixelFormatBGRA8Unorm: case MTLPixelFormatBGRA8Unorm_sRGB:
        case MTLPixelFormatR8Unorm: case MTLPixelFormatRG8Unorm:
        case MTLPixelFormatBC1_RGBA: case MTLPixelFormatBC1_RGBA_sRGB:
        case MTLPixelFormatBC2_RGBA: case MTLPixelFormatBC2_RGBA_sRGB:
        case MTLPixelFormatBC3_RGBA: case MTLPixelFormatBC3_RGBA_sRGB:
        case MTLPixelFormatBC4_RUnorm: case MTLPixelFormatBC5_RGUnorm:
        case MTLPixelFormatBC7_RGBAUnorm: case MTLPixelFormatBC7_RGBAUnorm_sRGB:
        case MTLPixelFormatASTC_4x4_LDR: case MTLPixelFormatASTC_4x4_sRGB: return true;
        default: return false;
    }
}
}

@implementation FXNvnColorPass {
    id<MTLRenderPipelineState> _pipeline;
    id<MTLSamplerState> _sampler;
}
- (instancetype)initWithLibrary:(id<MTLLibrary>)library error:(NSError**)error {
    if (error) *error = nil;
    if (!(self = [super init])) return nil;
    MTLRenderPipelineDescriptor* descriptor = [MTLRenderPipelineDescriptor new];
    descriptor.vertexFunction = [library newFunctionWithName:@"fusion_nvn_triangle"];
    descriptor.fragmentFunction = [library newFunctionWithName:@"fusion_nvn_color"];
    if (!descriptor.vertexFunction || !descriptor.fragmentFunction) {
        reject(error, @"Missing NVN color shaders");
        return nil;
    }
    descriptor.colorAttachments[0].pixelFormat = MTLPixelFormatRGBA8Unorm;
    _pipeline = [library.device newRenderPipelineStateWithDescriptor:descriptor error:error];
    if (!_pipeline) return nil;
    MTLSamplerDescriptor* sampler = [MTLSamplerDescriptor new];
    sampler.minFilter = sampler.magFilter = MTLSamplerMinMagFilterNearest;
    sampler.mipFilter = MTLSamplerMipFilterNearest;
    _sampler = [library.device newSamplerStateWithDescriptor:sampler];
    if (!_sampler) {
        reject(error, @"NVN sampler allocation failed");
        return nil;
    }
    return self;
}

- (BOOL)encode:(id<MTLCommandBuffer>)command source:(id<MTLTexture>)src
        destination:(id<MTLTexture>)dst level:(uint32_t)mip x:(uint32_t)x y:(uint32_t)y
        channels:(const uint8_t*)rgba error:(NSError**)error {
    if (error) *error = nil;
    if (!command || command.status != MTLCommandBufferStatusNotEnqueued ||
        command.device != _pipeline.device || !src || !dst ||
        src.device != command.device || dst.device != command.device)
        return reject(error, @"Invalid command buffer or mismatched device");
    if (src == dst || src.parentTexture || dst.parentTexture || src.buffer || dst.buffer ||
        src.hazardTrackingMode == MTLHazardTrackingModeUntracked ||
        dst.hazardTrackingMode == MTLHazardTrackingModeUntracked ||
        src.textureType != MTLTextureType2D || dst.textureType != MTLTextureType2D ||
        src.storageMode == MTLStorageModeMemoryless || dst.storageMode == MTLStorageModeMemoryless ||
        !supported(src.pixelFormat) || dst.pixelFormat != MTLPixelFormatRGBA8Unorm ||
        (src.usage && !(src.usage & MTLTextureUsageShaderRead)) ||
        (dst.usage && !(dst.usage & MTLTextureUsageRenderTarget)))
        return reject(error, @"Expected separate 2D source and RGBA8 render target");
    if (!rgba || mip >= src.mipmapLevelCount || mip >= 32)
        return reject(error, @"Invalid source mip or channel mapping");
    const NSUInteger w = MAX(src.width >> mip, 1u), h = MAX(src.height >> mip, 1u);
    if (x >= w || y >= h || dst.width > w-x || dst.height > h-y)
        return reject(error, @"NVN copy extends outside source mip");
    uint32_t data[4] = {x,y,mip,0};
    for (unsigned i = 0; i < 4; ++i) {
        if (rgba[i] > 5) return reject(error, @"Expected R, G, B, A, zero or one selector");
        data[3] |= uint32_t(rgba[i]) << (3*i);
    }
    MTLRenderPassDescriptor* pass = [MTLRenderPassDescriptor renderPassDescriptor];
    pass.colorAttachments[0].texture = dst;
    pass.colorAttachments[0].loadAction = MTLLoadActionDontCare;
    pass.colorAttachments[0].storeAction = MTLStoreActionStore;
    id<MTLRenderCommandEncoder> encoder = [command renderCommandEncoderWithDescriptor:pass];
    if (!encoder) return reject(error, @"Unable to create NVN render encoder");
    [encoder setRenderPipelineState:_pipeline];
    [encoder setFragmentTexture:src atIndex:0];
    [encoder setFragmentSamplerState:_sampler atIndex:0];
    [encoder setFragmentBytes:data length:sizeof(data) atIndex:0];
    [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [encoder endEncoding];
    return YES;
}
@end
