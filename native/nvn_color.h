#pragma once
#import <Metal/Metal.h>
#import <Foundation/Foundation.h>

// Create once from the trusted nvn_color.metal library, reuse across frames.
// The caller supplies a fresh or open command buffer with no active encoder.
// The pass covers the whole destination. The caller owns commit and completion.
typedef NS_ENUM(NSUInteger, FXNvnBlendMode) {
    FXNvnBlendReplace = 0,
    FXNvnBlendStraightAlpha = 1,
    FXNvnBlendPremultipliedAlpha = 2,
};

// Clip-space XY and normalized UV, with Metal's top-left texture origin.
typedef struct FXNvnVertex { float x, y, u, v; } FXNvnVertex;

// Host-owned decoded draw descriptor. Source index refers to the supplied
// texture table. Pointer inputs must remain valid until drawBatch returns.
typedef struct FXNvnDrawCommand {
    NSUInteger sourceIndex;
    const FXNvnVertex* vertices;
    NSUInteger vertexCount;
    const uint16_t* indices;
    NSUInteger indexCount;
    uint32_t level;
    MTLScissorRect scissor;
    const uint8_t* channels;
    FXNvnBlendMode blend;
    float depthValue;
    MTLCompareFunction compare;
    BOOL depthWrite;
} FXNvnDrawCommand;

@interface FXNvnColorPass : NSObject
- (instancetype)init NS_UNAVAILABLE;
- (instancetype)initWithLibrary:(id<MTLLibrary>)library error:(NSError**)error;
// Trusted generated fragment library, same device and indexed stage ABI.
- (instancetype)initWithLibrary:(id<MTLLibrary>)library
        fragmentLibrary:(id<MTLLibrary>)fragmentLibrary error:(NSError**)error;
- (BOOL)encode:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)source destination:(id<MTLTexture>)destination
        level:(uint32_t)level x:(uint32_t)x y:(uint32_t)y
        channels:(const uint8_t*)rgba error:(NSError**)error;
// Alpha modes load the existing destination; initialize its contents first.
// The output is source-over premultiplied RGB with accumulated alpha.
// Replace retains the previous API's overwrite behavior.
- (BOOL)encode:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)source destination:(id<MTLTexture>)destination
        level:(uint32_t)level x:(uint32_t)x y:(uint32_t)y
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend error:(NSError**)error;
// Draw a bounded triangle list (up to 192 indices) from CPU-owned data.
// Existing destination contents must be initialized. The scissor rectangle
// is in destination pixels. The caller owns command ordering and completion.
// Vertex/index data is copied into the command encoder before returning.
- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)source destination:(id<MTLTexture>)destination
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)level scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba error:(NSError**)error;
// Indexed geometry with the same source-over blend semantics as encode.
- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)source destination:(id<MTLTexture>)destination
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)level scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend error:(NSError**)error;
// Depth-tested indexed geometry. Depth is a uniform normalized [0,1]
// value per draw; the caller initializes the separate Depth32Float texture.
// Only less/less-equal/greater/greater-equal/always are supported here.
- (BOOL)drawIndexed:(id<MTLCommandBuffer>)command
        source:(id<MTLTexture>)source destination:(id<MTLTexture>)destination
        vertices:(const FXNvnVertex*)vertices vertexCount:(NSUInteger)vertexCount
        indices:(const uint16_t*)indices indexCount:(NSUInteger)indexCount
        level:(uint32_t)level scissor:(MTLScissorRect)scissor
        channels:(const uint8_t*)rgba blend:(FXNvnBlendMode)blend
        depth:(id<MTLTexture>)depth value:(float)value
        compare:(MTLCompareFunction)compare write:(BOOL)write error:(NSError**)error;
// Execute 1–16 ordered draws in one render pass. All resource references,
// geometry and states are checked before encoding any draw. Destination and
// optional depth texture must be initialized; sources may not alias them.
// Resources and arrays are host-owned, not a guest command stream ABI.
- (BOOL)drawBatch:(id<MTLCommandBuffer>)command
        sources:(NSArray<id<MTLTexture>>*)sources
        destination:(id<MTLTexture>)destination depth:(id<MTLTexture>)depth
        draws:(const FXNvnDrawCommand*)draws count:(NSUInteger)count
        error:(NSError**)error;
@end
