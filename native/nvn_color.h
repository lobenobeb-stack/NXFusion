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

@interface FXNvnColorPass : NSObject
- (instancetype)init NS_UNAVAILABLE;
- (instancetype)initWithLibrary:(id<MTLLibrary>)library error:(NSError**)error;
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
@end
