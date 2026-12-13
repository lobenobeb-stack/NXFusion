// Compile on Apple macOS only. Reports the actual default GPU capabilities.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <cstring>
int main(int argc, char** argv) {
    @autoreleasepool {
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (!device) return 2;
        if (argc == 2 && std::strcmp(argv[1],"--require-apple3") == 0 &&
            ![device supportsFamily:MTLGPUFamilyApple3]) return 2;
        auto desc = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatASTC_4x4_LDR width:4 height:4 mipmapped:NO];
        desc.usage = MTLTextureUsageShaderRead;
        id<MTLTexture> astc = [device newTextureWithDescriptor:desc];
        printf("GPU: %s\nBC: %s\nASTC allocation: %s\n", device.name.UTF8String, device.supportsBCTextureCompression ? "yes" : "no", astc ? "yes" : "no");
        // Successful allocation is not proof of decoding correctness or GPU transcoding.
    }
}
