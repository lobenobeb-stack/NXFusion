#import "metal_cache091.h"
#include <iostream>
#include <stdexcept>
static void require(bool ok, const char* msg) { if (!ok) throw std::runtime_error(msg); }
static void verify(id<MTLDevice> dev, id<MTLComputePipelineState> p, uint32_t expected) {
    id<MTLCommandQueue> q = [dev newCommandQueue];
    id<MTLBuffer> buf = [dev newBufferWithLength:sizeof(uint32_t) options:MTLResourceStorageModeShared];
    require(q && buf, "GPU allocation failed");
    *static_cast<uint32_t*>(buf.contents) = 0;
    id<MTLCommandBuffer> cmd = [q commandBuffer];
    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
    require(cmd && enc, "GPU encoder failed");
    [enc setComputePipelineState:p]; [enc setBuffer:buf offset:0 atIndex:0];
    [enc dispatchThreads:MTLSizeMake(1,1,1) threadsPerThreadgroup:MTLSizeMake(1,1,1)];
    [enc endEncoding]; [cmd commit]; [cmd waitUntilCompleted];
    require(cmd.status == MTLCommandBufferStatusCompleted, "GPU execution failed");
    require(*static_cast<uint32_t*>(buf.contents) == expected, "shader result mismatch");
}
int main(int argc, const char** argv) { @autoreleasepool { try {
    require(argc == 3, "usage: test cache-directory cold|warm|corrupt|changed");
    NSURL* dir = [NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[1]] isDirectory:YES];
    NSString* mode = [NSString stringWithUTF8String:argv[2]];
    bool changed = [mode isEqualToString:@"changed"];
    require(changed || [mode isEqualToString:@"cold"] || [mode isEqualToString:@"warm"] || [mode isEqualToString:@"corrupt"], "invalid mode");
    if ([mode isEqualToString:@"corrupt"]) {
        NSArray<NSURL*>* files = [NSFileManager.defaultManager contentsOfDirectoryAtURL:dir includingPropertiesForKeys:nil options:0 error:nullptr];
        unsigned count = 0;
        for (NSURL* f in files) if ([f.pathExtension isEqualToString:@"archive"]) {
            require([@"invalid archive" writeToURL:f atomically:YES encoding:NSUTF8StringEncoding error:nullptr], "cannot corrupt fixture"); ++count;
        }
        require(count == 1, "expected exactly one archive before corrupt test");
    }
    NSString* src = [NSString stringWithFormat:@"#include <metal_stdlib>\nusing namespace metal;\nkernel void probe(device uint* out [[buffer(0)]]) { out[0]=%u; }", changed ? 99u : 42u];
    id<MTLDevice> dev = MTLCreateSystemDefaultDevice(); require(dev != nil, "no Metal device");
    unsigned route = 0; NSError* error = nil;
    id<MTLComputePipelineState> p = fx_cached_compute091(dev, src, @"probe", dir, &route, &error);
    if (!p && error) std::cerr << error.localizedDescription.UTF8String << '\n';
    require(p != nil, "pipeline creation failed"); verify(dev,p,changed?99u:42u);
    unsigned expected = [mode isEqualToString:@"warm"] ? 2 : 1;
    require(route == expected, "archive route was not verified");
    std::cout << argv[2] << ": route=" << route << "; GPU output matched\n";
    return 0;
} catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; } } }
