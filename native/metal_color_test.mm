#import "nvn_color.h"
#include <cstdio>
#include <cstring>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Color pass check failed at %d: %s\n", __LINE__, error.localizedDescription.UTF8String ?: #test); return 1; } } while (0)

int main(int argc, char** argv) {
    @autoreleasepool {
        NSError* error = nil;
        CHECK(argc == 2);
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        CHECK(device && [device supportsFamily:MTLGPUFamilyApple3]);
        NSString* code = [NSString stringWithContentsOfFile:[NSString stringWithUTF8String:argv[1]]
                                                 encoding:NSUTF8StringEncoding error:&error];
        CHECK(code);
        auto library = [device newLibraryWithSource:code options:nil error:&error];
        CHECK(library);
        FXNvnColorPass* pass = [[FXNvnColorPass alloc] initWithLibrary:library error:&error];
        CHECK(pass);
        auto make = ^id<MTLTexture>(NSUInteger w, NSUInteger h, BOOL mips) {
            auto desc = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm
                                                                           width:w height:h mipmapped:mips];
            desc.storageMode = MTLStorageModeShared;
            desc.usage = MTLTextureUsageShaderRead | MTLTextureUsageRenderTarget;
            return [device newTextureWithDescriptor:desc];
        };
        auto src = make(10, 8, YES), dst = make(3, 2, NO), second = make(3, 2, NO);
        CHECK(src && dst && second);
        uint8_t pixels[80];
        for (unsigned i=0;i<80;++i) pixels[i] = uint8_t(7*i+13);
        [src replaceRegion:MTLRegionMake2D(0,0,5,4) mipmapLevel:1 withBytes:pixels bytesPerRow:20];
        auto queue = [device newCommandQueue];
        auto cmd = [queue commandBuffer];
        CHECK(cmd);
        const uint8_t map[] = {2,0,4,5}, invalid[] = {6,0,3,1}, identity[] = {0,1,2,3};
        CHECK(![pass encode:cmd source:src destination:dst level:1 x:3 y:0 channels:map error:&error] && error);
        CHECK(![pass encode:cmd source:src destination:dst level:99 x:0 y:0 channels:map error:&error] && error);
        CHECK(![pass encode:cmd source:src destination:src level:0 x:0 y:0 channels:map error:&error] && error);
        auto raw = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm
                                                                     width:3 height:2 mipmapped:NO];
        raw.usage = MTLTextureUsageRenderTarget;
        raw.hazardTrackingMode = MTLHazardTrackingModeUntracked;
        auto untracked = [device newTextureWithDescriptor:raw];
        CHECK(untracked && ![pass encode:cmd source:src destination:untracked level:0 x:0 y:0 channels:map error:&error] && error);
        CHECK(![pass encode:cmd source:src destination:dst level:0 x:0 y:0 channels:invalid error:&error] && error);
        CHECK([pass encode:cmd source:src destination:dst level:1 x:2 y:1 channels:map error:&error] && !error);
        CHECK([pass encode:cmd source:dst destination:second level:0 x:0 y:0 channels:identity error:&error]);
        [cmd commit];
        [cmd waitUntilCompleted];
        CHECK(cmd.status == MTLCommandBufferStatusCompleted);
        CHECK(![pass encode:cmd source:src destination:dst level:1 x:2 y:1 channels:map error:&error]);
        uint8_t output[24];
        [second getBytes:output bytesPerRow:12 fromRegion:MTLRegionMake2D(0,0,3,2) mipmapLevel:0];
        for (unsigned i=0;i<6;++i) {
            unsigned j = 4*((1+i/3)*5+2+i%3);
            const uint8_t expected[] = {pixels[j+2],pixels[j],0,255};
            CHECK(std::memcmp(output+i*4, expected, 4)==0);
        }
        // Exercise both blend pipelines against known initialized RGBA8
        // values and confirm that the old copy API still overwrites.
        auto layer = make(1,1,NO), base = make(1,1,NO), premul = make(1,1,NO);
        CHECK(layer && base && premul);
        const uint8_t bg[] = {0,0,255,255}, fg[] = {255,0,0,128};
        const uint8_t pm[] = {128,0,0,128};
        [layer replaceRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0 withBytes:fg bytesPerRow:4];
        [base replaceRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0 withBytes:bg bytesPerRow:4];
        [premul replaceRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0 withBytes:pm bytesPerRow:4];
        auto blendCmd = [queue commandBuffer];
        CHECK(blendCmd);
        CHECK(![pass encode:blendCmd source:layer destination:base level:0 x:0 y:0
                    channels:identity blend:static_cast<FXNvnBlendMode>(99) error:&error] && error);
        CHECK([pass encode:blendCmd source:layer destination:base level:0 x:0 y:0
                    channels:identity blend:FXNvnBlendStraightAlpha error:&error] && !error);
        [blendCmd commit]; [blendCmd waitUntilCompleted];
        CHECK(blendCmd.status == MTLCommandBufferStatusCompleted);
        uint8_t blended[4];
        [base getBytes:blended bytesPerRow:4 fromRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0];
        CHECK(blended[0]>=127 && blended[0]<=129 && blended[1]==0 &&
              blended[2]>=126 && blended[2]<=128 && blended[3]==255);
        [base replaceRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0 withBytes:bg bytesPerRow:4];
        auto pmCmd = [queue commandBuffer];
        CHECK(pmCmd);
        CHECK([pass encode:pmCmd source:premul destination:base level:0 x:0 y:0
                    channels:identity blend:FXNvnBlendPremultipliedAlpha error:&error] && !error);
        [pmCmd commit]; [pmCmd waitUntilCompleted];
        CHECK(pmCmd.status == MTLCommandBufferStatusCompleted);
        uint8_t pmOutput[4];
        [base getBytes:pmOutput bytesPerRow:4 fromRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0];
        for (unsigned c=0;c<4;++c)
            CHECK(int(pmOutput[c])-int(blended[c])<=1 && int(blended[c])-int(pmOutput[c])<=1);
    }
    return 0;
}
