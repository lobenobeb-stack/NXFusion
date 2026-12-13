#import "nvn_color.h"
#include <cstdio>
#include <cstring>
#include <limits>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Color pass check failed at %d: %s\n", __LINE__, error.localizedDescription.UTF8String ?: #test); return 1; } } while (0)

int main(int argc, char** argv) {
    @autoreleasepool {
        NSError* error = nil;
        CHECK(argc == 2 || argc == 3);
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
        // A real indexed quad with scissor clipping and untouched border.
        auto green=make(1,1,NO), target=make(4,4,NO);
        CHECK(green && target);
        const uint8_t greenPixel[]={0,255,0,255};
        uint8_t canvas[64];
        for (unsigned i=0;i<16;++i) std::memcpy(canvas+4*i,bg,4);
        [green replaceRegion:MTLRegionMake2D(0,0,1,1) mipmapLevel:0 withBytes:greenPixel bytesPerRow:4];
        [target replaceRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0 withBytes:canvas bytesPerRow:16];
        FXNvnVertex quad[]={{-1,-1,0,1},{1,-1,1,1},{1,1,1,0},{-1,1,0,0}};
        const uint16_t ix[]={0,1,2,0,2,3}, bad[]={0,1,4};
        const MTLScissorRect clip={1,1,2,2}, invalidClip={3,3,2,2};
        auto draw=[queue commandBuffer];
        CHECK(draw);
        CHECK(![pass drawIndexed:draw source:green destination:target vertices:quad vertexCount:4
                    indices:bad indexCount:3 level:0 scissor:clip channels:identity error:&error] && error);
        CHECK(![pass drawIndexed:draw source:green destination:target vertices:quad vertexCount:4
                    indices:ix indexCount:6 level:0 scissor:invalidClip channels:identity error:&error] && error);
        const float saved=quad[0].x;
        quad[0].x=std::numeric_limits<float>::quiet_NaN();
        CHECK(![pass drawIndexed:draw source:green destination:target vertices:quad vertexCount:4
                    indices:ix indexCount:6 level:0 scissor:clip channels:identity error:&error] && error);
        quad[0].x=saved;
        CHECK([pass drawIndexed:draw source:green destination:target vertices:quad vertexCount:4
                    indices:ix indexCount:6 level:0 scissor:clip channels:identity error:&error] && !error);
        [draw commit]; [draw waitUntilCompleted];
        CHECK(draw.status==MTLCommandBufferStatusCompleted);
        [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
        for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
            const uint8_t* expected=(x>=1&&x<=2&&y>=1&&y<=2)?greenPixel:bg;
            CHECK(std::memcmp(canvas+4*(y*4+x),expected,4)==0);
        }
        // Both alpha variants must blend inside the scissor and preserve its border.
        for (unsigned mode=0;mode<2;++mode) {
            for (unsigned i=0;i<16;++i) std::memcpy(canvas+4*i,bg,4);
            [target replaceRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0 withBytes:canvas bytesPerRow:16];
            auto alphaCmd=[queue commandBuffer];
            auto texture=mode==0?layer:premul;
            FXNvnBlendMode blendMode=mode==0?FXNvnBlendStraightAlpha:FXNvnBlendPremultipliedAlpha;
            CHECK(alphaCmd);
            CHECK(![pass drawIndexed:alphaCmd source:texture destination:target vertices:quad vertexCount:4
                        indices:ix indexCount:6 level:0 scissor:clip channels:identity
                        blend:static_cast<FXNvnBlendMode>(99) error:&error] && error);
            CHECK([pass drawIndexed:alphaCmd source:texture destination:target vertices:quad vertexCount:4
                        indices:ix indexCount:6 level:0 scissor:clip channels:identity blend:blendMode error:&error] && !error);
            [alphaCmd commit]; [alphaCmd waitUntilCompleted];
            CHECK(alphaCmd.status==MTLCommandBufferStatusCompleted);
            [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
            for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
                const uint8_t* pixel=canvas+4*(y*4+x);
                if (x>=1&&x<=2&&y>=1&&y<=2) {
                    CHECK(pixel[0]>=127 && pixel[0]<=129 && pixel[1]==0 && pixel[2]>=126 && pixel[2]<=128 && pixel[3]==255);
                } else CHECK(std::memcmp(pixel,bg,4)==0);
            }
        }
        // Depth test: nearer green writes depth; farther red must fail.
        auto depthDesc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatDepth32Float width:4 height:4 mipmapped:NO];
        depthDesc.storageMode=MTLStorageModePrivate;
        depthDesc.usage=MTLTextureUsageRenderTarget;
        auto depth=[device newTextureWithDescriptor:depthDesc];
        CHECK(depth);
        auto depthCmd=[queue commandBuffer];
        auto clear=[MTLRenderPassDescriptor renderPassDescriptor];
        clear.depthAttachment.texture=depth;
        clear.depthAttachment.loadAction=MTLLoadActionClear;
        clear.depthAttachment.clearDepth=1;
        clear.depthAttachment.storeAction=MTLStoreActionStore;
        clear.colorAttachments[0].texture=target;
        clear.colorAttachments[0].loadAction=MTLLoadActionClear;
        clear.colorAttachments[0].clearColor=MTLClearColorMake(0,0,1,1);
        clear.colorAttachments[0].storeAction=MTLStoreActionStore;
        auto clearEncoder=[depthCmd renderCommandEncoderWithDescriptor:clear];
        CHECK(clearEncoder);[clearEncoder endEncoding];
        CHECK(![pass drawIndexed:depthCmd source:green destination:target vertices:quad vertexCount:4
              indices:ix indexCount:6 level:0 scissor:clip channels:identity blend:FXNvnBlendReplace
              depth:target value:0.2f compare:MTLCompareFunctionLess write:YES error:&error] && error);
        CHECK([pass drawIndexed:depthCmd source:green destination:target vertices:quad vertexCount:4
              indices:ix indexCount:6 level:0 scissor:clip channels:identity blend:FXNvnBlendReplace
              depth:depth value:0.2f compare:MTLCompareFunctionLess write:YES error:&error] && !error);
        CHECK([pass drawIndexed:depthCmd source:layer destination:target vertices:quad vertexCount:4
              indices:ix indexCount:6 level:0 scissor:clip channels:identity blend:FXNvnBlendReplace
              depth:depth value:0.8f compare:MTLCompareFunctionLess write:YES error:&error] && !error);
        [depthCmd commit];[depthCmd waitUntilCompleted];
        CHECK(depthCmd.status==MTLCommandBufferStatusCompleted);
        [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
        for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
            const uint8_t* expected=(x>=1&&x<=2&&y>=1&&y<=2)?greenPixel:bg;
            CHECK(std::memcmp(canvas+4*(y*4+x),expected,4)==0);
        }
        // Batch resource binding, ordering, state changes and rejection
        // before any encoding. First draw is green; second alpha blends red.
        for (unsigned i=0;i<16;++i) std::memcpy(canvas+4*i,bg,4);
        [target replaceRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0 withBytes:canvas bytesPerRow:16];
        NSArray<id<MTLTexture>>* sources=@[green,layer];
        FXNvnDrawCommand batch[]={
            {0,quad,4,ix,6,0,clip,identity,FXNvnBlendReplace,0,MTLCompareFunctionAlways,NO},
            {1,quad,4,ix,6,0,clip,identity,FXNvnBlendStraightAlpha,0,MTLCompareFunctionAlways,NO}
        };
        auto rejected=[queue commandBuffer];
        batch[1].sourceIndex=2;
        CHECK(![pass drawBatch:rejected sources:sources destination:target depth:nil
                     draws:batch count:2 error:&error] && error);
        batch[1].sourceIndex=1;
        CHECK(![pass drawBatch:rejected sources:sources destination:target depth:nil
                     draws:batch count:17 error:&error] && error);
        batch[1].indices=bad;batch[1].indexCount=3;
        CHECK(![pass drawBatch:rejected sources:sources destination:target depth:nil
                     draws:batch count:2 error:&error] && error);
        batch[1].indices=ix;batch[1].indexCount=6;
        [rejected commit];[rejected waitUntilCompleted];
        CHECK(rejected.status==MTLCommandBufferStatusCompleted);
        [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
        for (unsigned i=0;i<16;++i) CHECK(std::memcmp(canvas+4*i,bg,4)==0);
        auto batched=[queue commandBuffer];
        CHECK([pass drawBatch:batched sources:sources destination:target depth:nil
                    draws:batch count:2 error:&error] && !error);
        [batched commit];[batched waitUntilCompleted];
        CHECK(batched.status==MTLCommandBufferStatusCompleted);
        [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
        for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
            const uint8_t* pixel=canvas+4*(y*4+x);
            if (x>=1&&x<=2&&y>=1&&y<=2)
                CHECK(pixel[0]>=127 && pixel[0]<=129 && pixel[1]>=126 && pixel[1]<=128 && pixel[2]==0 && pixel[3]==255);
            else CHECK(std::memcmp(pixel,bg,4)==0);
        }
        // Reuse depth from the earlier fixture: first draw behind green
        // is rejected by depth; second closer draw overwrites the clipped area.
        batch[0].sourceIndex=0;batch[0].depthValue=0.8f;batch[0].compare=MTLCompareFunctionLess;batch[0].depthWrite=YES;
        batch[1].sourceIndex=1;batch[1].depthValue=0.1f;batch[1].compare=MTLCompareFunctionLess;batch[1].depthWrite=YES;
        batch[1].blend=FXNvnBlendReplace;
        auto depthBatch=[queue commandBuffer];
        CHECK([pass drawBatch:depthBatch sources:sources destination:target depth:depth
                    draws:batch count:2 error:&error] && !error);
        [depthBatch commit];[depthBatch waitUntilCompleted];
        CHECK(depthBatch.status==MTLCommandBufferStatusCompleted);
        [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
        for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
            const uint8_t* expected=(x>=1&&x<=2&&y>=1&&y<=2)?fg:bg;
            CHECK(std::memcmp(canvas+4*(y*4+x),expected,4)==0);
        }
        if (argc==3) {
            NSString* fragmentCode=[NSString stringWithContentsOfFile:[NSString stringWithUTF8String:argv[2]]
                                                encoding:NSUTF8StringEncoding error:&error];
            CHECK(fragmentCode);
            auto fragmentLibrary=[device newLibraryWithSource:fragmentCode options:nil error:&error];
            CHECK(fragmentLibrary);
            CHECK(![[FXNvnColorPass alloc] initWithLibrary:library fragmentLibrary:library error:&error] && error);
            auto program=[[FXNvnColorPass alloc] initWithLibrary:library fragmentLibrary:fragmentLibrary error:&error];
            CHECK(program && !error);
            for (unsigned i=0;i<16;++i) std::memcpy(canvas+4*i,bg,4);
            [target replaceRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0 withBytes:canvas bytesPerRow:16];
            auto command=[queue commandBuffer];
            CHECK([program drawIndexed:command source:green destination:target vertices:quad vertexCount:4
                 indices:ix indexCount:6 level:0 scissor:clip channels:identity error:&error] && !error);
            [command commit];[command waitUntilCompleted];
            CHECK(command.status==MTLCommandBufferStatusCompleted);
            [target getBytes:canvas bytesPerRow:16 fromRegion:MTLRegionMake2D(0,0,4,4) mipmapLevel:0];
            const uint8_t magenta[]={255,0,255,255};
            for (unsigned y=0;y<4;++y) for (unsigned x=0;x<4;++x) {
                const uint8_t* expected=(x>=1&&x<=2&&y>=1&&y<=2)?magenta:bg;
                CHECK(std::memcmp(canvas+4*(y*4+x),expected,4)==0);
            }
        }
    }
    return 0;
}
