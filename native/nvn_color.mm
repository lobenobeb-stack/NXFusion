#import "nvn_color.h"
#include <array>
#include <cmath>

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
    id<MTLRenderPipelineState> _indexed;
    id<MTLRenderPipelineState> _indexedStraight;
    id<MTLRenderPipelineState> _indexedPremultiplied;
    id<MTLRenderPipelineState> _straight;
    id<MTLRenderPipelineState> _premultiplied;
    id<MTLSamplerState> _sampler;
    id<MTLRenderPipelineState> _depthPipelines[3];
    id<MTLDepthStencilState> _depthStates[8][2];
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
    // Keep the original copy pipeline usable even if the optional blend
    // pipelines cannot be allocated. All pipelines are immutable thereafter.
    auto color = descriptor.colorAttachments[0];
    color.blendingEnabled = YES;
    color.rgbBlendOperation = MTLBlendOperationAdd;
    color.alphaBlendOperation = MTLBlendOperationAdd;
    color.sourceRGBBlendFactor = MTLBlendFactorSourceAlpha;
    color.destinationRGBBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    color.sourceAlphaBlendFactor = MTLBlendFactorOne;
    color.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    _straight = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
    color.sourceRGBBlendFactor = MTLBlendFactorOne;
    _premultiplied = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
    descriptor.vertexFunction = [library newFunctionWithName:@"fusion_nvn_indexed_vertex"];
    descriptor.fragmentFunction = [library newFunctionWithName:@"fusion_nvn_indexed_color"];
    color.blendingEnabled = NO;
    if (descriptor.vertexFunction && descriptor.fragmentFunction) {
        _indexed = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
        color.blendingEnabled = YES;
        color.sourceRGBBlendFactor = MTLBlendFactorSourceAlpha;
        _indexedStraight = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
        color.sourceRGBBlendFactor = MTLBlendFactorOne;
        _indexedPremultiplied = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
        descriptor.depthAttachmentPixelFormat = MTLPixelFormatDepth32Float;
        for (unsigned i=0;i<3;++i) {
            color.blendingEnabled = i!=0;
            color.sourceRGBBlendFactor = i==1?MTLBlendFactorSourceAlpha:MTLBlendFactorOne;
            _depthPipelines[i] = [library.device newRenderPipelineStateWithDescriptor:descriptor error:nullptr];
        }
        for (MTLCompareFunction fn : {MTLCompareFunctionLess, MTLCompareFunctionLessEqual,
                 MTLCompareFunctionGreater, MTLCompareFunctionGreaterEqual, MTLCompareFunctionAlways}) {
            for (unsigned w=0;w<2;++w) {
                auto ds=[MTLDepthStencilDescriptor new];
                ds.depthCompareFunction=fn;
                ds.depthWriteEnabled=w!=0;
                _depthStates[fn][w]=[library.device newDepthStencilStateWithDescriptor:ds];
            }
        }
    }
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
    return [self encode:command source:src destination:dst level:mip x:x y:y
               channels:rgba blend:FXNvnBlendReplace error:error];
}

- (BOOL)encode:(id<MTLCommandBuffer>)command source:(id<MTLTexture>)src
        destination:(id<MTLTexture>)dst level:(uint32_t)mip x:(uint32_t)x y:(uint32_t)y
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend error:(NSError**)error {
    if (error) *error = nil;
    id<MTLRenderPipelineState> pipeline = nil;
    switch (blend) {
        case FXNvnBlendReplace: pipeline = _pipeline; break;
        case FXNvnBlendStraightAlpha: pipeline = _straight; break;
        case FXNvnBlendPremultipliedAlpha: pipeline = _premultiplied; break;
        default: return reject(error, @"Unsupported NVN blend mode");
    }
    if (!pipeline) return reject(error, @"Requested blend pipeline unavailable");
    if (!command || command.status != MTLCommandBufferStatusNotEnqueued ||
        command.device != _pipeline.device || !src || !dst ||
        src.device != command.device || dst.device != command.device)
        return reject(error, @"Invalid command buffer or mismatched device");
    if (src == dst || src.parentTexture || dst.parentTexture || src.buffer || dst.buffer ||
        src.heap || dst.heap ||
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
    pass.colorAttachments[0].loadAction = blend == FXNvnBlendReplace ? MTLLoadActionDontCare : MTLLoadActionLoad;
    pass.colorAttachments[0].storeAction = MTLStoreActionStore;
    id<MTLRenderCommandEncoder> encoder = [command renderCommandEncoderWithDescriptor:pass];
    if (!encoder) return reject(error, @"Unable to create NVN render encoder");
    [encoder setRenderPipelineState:pipeline];
    [encoder setFragmentTexture:src atIndex:0];
    [encoder setFragmentSamplerState:_sampler atIndex:0];
    [encoder setFragmentBytes:data length:sizeof(data) atIndex:0];
    [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [encoder endEncoding];
    return YES;
}

- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)src destination:(id<MTLTexture>)dst
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)mip scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba error:(NSError**)error {
    return [self drawIndexed:command source:src destination:dst vertices:vertices vertexCount:vertexCount
                 indices:indices indexCount:indexCount level:mip scissor:scissor channels:rgba
                   blend:FXNvnBlendReplace error:error];
}

- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)src destination:(id<MTLTexture>)dst
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)mip scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend error:(NSError**)error {
    return [self drawIndexed:command source:src destination:dst vertices:vertices vertexCount:vertexCount
                 indices:indices indexCount:indexCount level:mip scissor:scissor channels:rgba blend:blend
                   depth:nil value:0 compare:MTLCompareFunctionAlways write:NO error:error];
}

- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)src destination:(id<MTLTexture>)dst
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)mip scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend
        depth:(id<MTLTexture>)depth value:(float)value
        compare:(MTLCompareFunction)compare write:(BOOL)write error:(NSError**)error {
    if (error) *error = nil;
    id<MTLRenderPipelineState> pipeline = nil;
    switch (blend) {
        case FXNvnBlendReplace: pipeline = _indexed; break;
        case FXNvnBlendStraightAlpha: pipeline = _indexedStraight; break;
        case FXNvnBlendPremultipliedAlpha: pipeline = _indexedPremultiplied; break;
        default: return reject(error, @"Unsupported indexed blend mode");
    }
    id<MTLDepthStencilState> depthState=nil;
    if (depth) {
        if (compare>=8 || !_depthStates[compare][write?1:0] ||
            !std::isfinite(value) || value<0 || value>1)
            return reject(error, @"Unsupported depth state or value");
        pipeline=_depthPipelines[blend];
        depthState=_depthStates[compare][write?1:0];
    } else if (write || compare!=MTLCompareFunctionAlways || value!=0) {
        return reject(error, @"Depth state requires a depth texture");
    }
    if (!pipeline) return reject(error, @"Requested indexed pipeline unavailable");
    if (!command || command.status != MTLCommandBufferStatusNotEnqueued ||
        command.device != pipeline.device || !src || !dst ||
        src.device != command.device || dst.device != command.device)
        return reject(error, @"Invalid command buffer or mismatched device");
    if (src == dst || src.parentTexture || dst.parentTexture || src.buffer || dst.buffer ||
        src.heap || dst.heap ||
        src.hazardTrackingMode == MTLHazardTrackingModeUntracked ||
        dst.hazardTrackingMode == MTLHazardTrackingModeUntracked ||
        src.textureType != MTLTextureType2D || dst.textureType != MTLTextureType2D ||
        src.storageMode == MTLStorageModeMemoryless || dst.storageMode == MTLStorageModeMemoryless ||
        !supported(src.pixelFormat) || dst.pixelFormat != MTLPixelFormatRGBA8Unorm ||
        (src.usage && !(src.usage & MTLTextureUsageShaderRead)) ||
        (dst.usage && !(dst.usage & MTLTextureUsageRenderTarget)))
        return reject(error, @"Expected separate tracked 2D textures without aliased storage");
    if (depth && (depth.device!=command.device || depth==src || depth==dst ||
        depth.parentTexture || depth.buffer || depth.heap ||
        depth.textureType!=MTLTextureType2D || depth.pixelFormat!=MTLPixelFormatDepth32Float ||
        depth.width!=dst.width || depth.height!=dst.height ||
        depth.storageMode==MTLStorageModeMemoryless ||
        depth.hazardTrackingMode==MTLHazardTrackingModeUntracked ||
        (depth.usage && !(depth.usage&MTLTextureUsageRenderTarget))))
        return reject(error, @"Expected a separate tracked matching Depth32Float target");
    if (!vertices || !indices || !vertexCount || vertexCount > 192 ||
        !indexCount || indexCount > 192 || indexCount % 3 ||
        !rgba || mip >= src.mipmapLevelCount)
        return reject(error, @"Invalid indexed draw arguments");
    if (!scissor.width || !scissor.height || scissor.x >= dst.width || scissor.y >= dst.height ||
        scissor.width > dst.width-scissor.x || scissor.height > dst.height-scissor.y)
        return reject(error, @"Invalid destination scissor");
    uint32_t data[2] = {mip,0};
    for (unsigned i=0;i<4;++i) {
        if (rgba[i]>5) return reject(error, @"Invalid channel mapping");
        data[1] |= uint32_t(rgba[i]) << (3*i);
    }
    // Bounded expansion avoids GPU allocation or unsafe index fetches.
    // 192 * 16 = 3072 bytes, below Metal's 4 KiB setVertexBytes limit.
    static_assert(sizeof(FXNvnVertex)==16, "Unexpected vertex ABI");
    std::array<FXNvnVertex,192> expanded{};
    for (NSUInteger i=0;i<indexCount;++i) {
        if (indices[i]>=vertexCount) return reject(error, @"Index outside vertex list");
        const auto v = vertices[indices[i]];
        if (!std::isfinite(v.x) || !std::isfinite(v.y) ||
            !std::isfinite(v.u) || !std::isfinite(v.v) ||
            std::fabs(v.x)>16 || std::fabs(v.y)>16 ||
            std::fabs(v.u)>16 || std::fabs(v.v)>16)
            return reject(error, @"Nonfinite or out-of-range vertex");
        expanded[i]=v;
    }
    MTLRenderPassDescriptor* pass = [MTLRenderPassDescriptor renderPassDescriptor];
    pass.colorAttachments[0].texture=dst;
    pass.colorAttachments[0].loadAction=MTLLoadActionLoad;
    pass.colorAttachments[0].storeAction=MTLStoreActionStore;
    if (depth) {
        pass.depthAttachment.texture=depth;
        pass.depthAttachment.loadAction=MTLLoadActionLoad;
        pass.depthAttachment.storeAction=MTLStoreActionStore;
    }
    id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
    if (!encoder) return reject(error, @"Unable to create indexed render encoder");
    [encoder setRenderPipelineState:pipeline];
    if (depthState) [encoder setDepthStencilState:depthState];
    [encoder setVertexBytes:&value length:sizeof(value) atIndex:1];
    [encoder setCullMode:MTLCullModeNone];
    [encoder setScissorRect:scissor];
    [encoder setVertexBytes:expanded.data() length:indexCount*sizeof(FXNvnVertex) atIndex:0];
    [encoder setFragmentTexture:src atIndex:0];
    [encoder setFragmentSamplerState:_sampler atIndex:0];
    [encoder setFragmentBytes:data length:sizeof(data) atIndex:0];
    [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:indexCount];
    [encoder endEncoding];
    return YES;
}
@end
