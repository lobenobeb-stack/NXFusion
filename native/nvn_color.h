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
@end
