/* NXFusion 0.62: optional packaged BC1–3 linear LDR ASTC dispatch.
 * Existing texture format, residency, and blit scheduling remain unchanged.
 * No dynamic-copy interception. Default off; synchronous separate queue.
 */
static int fusion_gpu_bc_upload(uint32_t pf, const uint8_t *src, size_t sp,
                                 uint32_t w, uint32_t h, uint8_t *dst, size_t dp) {
    const char *enable = getenv("DM_FUSION_GPU_ASTC");
    if (!enable || strcmp(enable,"1") || !src || !dst || !w || !h || w>8192 || h>8192) return 0;
    unsigned fmt = pf==130 ? 1 : pf==132 ? 2 : pf==134 ? 3 : 0;
    if (!fmt || bc_soft_target(pf,NULL)!=204 || !g_dev ||
        ![g_dev supportsFamily:MTLGPUFamilyApple3] || [g_dev supportsBCTextureCompression]) return 0;
    size_t bx=(w+3u)/4u, by=(h+3u)/4u, n=bx*by;
    size_t inrow=bx*(fmt==1?8u:16u), outrow=bx*16u;
    size_t ib=inrow*by, ob=outrow*by, eb=n*sizeof(uint32_t);
    if (n<1024 || sp<inrow || dp<outrow || ib+ob+eb>16u*1024u*1024u) return 0;
    @autoreleasepool {
        static id<MTLDevice> device;
        static id<MTLCommandQueue> queue;
        static id<MTLComputePipelineState> pipeline;
        static dispatch_once_t once;
        dispatch_once(&once, ^{
            device=g_dev;
            NSError *error=nil;
            id<MTLLibrary> lib=[device newLibraryWithSource:FUSION_SHADER_SOURCE options:nil error:&error];
            if (lib) {
                id<MTLFunction> fn=[lib newFunctionWithName:@"fusion_bc_astc_fast"];
                if (fn) pipeline=[device newComputePipelineStateWithFunction:fn error:&error];
            }
            if (pipeline) queue=[device newCommandQueue];
        });
        if (device!=g_dev || !queue || !pipeline) return 0;
        id<MTLBuffer> input=[device newBufferWithLength:ib options:MTLResourceStorageModeShared];
        id<MTLBuffer> output=[device newBufferWithLength:ob options:MTLResourceStorageModeShared];
        id<MTLBuffer> errors=[device newBufferWithLength:eb options:MTLResourceStorageModeShared];
        if (!input || !output || !errors || !input.contents || !output.contents || !errors.contents) return 0;
        for (size_t y=0;y<by;y++) memcpy((uint8_t*)input.contents+y*inrow,src+y*sp,inrow);
        memset(errors.contents,0xff,eb);
        id<MTLCommandBuffer> cmd=[queue commandBuffer];
        id<MTLComputeCommandEncoder> enc=[cmd computeCommandEncoder];
        if (!enc) return 0;
        uint32_t dims[2]={w,h};
        [enc setComputePipelineState:pipeline];
        [enc setBuffer:input offset:0 atIndex:0];
        [enc setBuffer:output offset:0 atIndex:1];
        [enc setBuffer:errors offset:0 atIndex:2];
        [enc setBytes:dims length:sizeof dims atIndex:3];
        [enc setBytes:&fmt length:sizeof fmt atIndex:4];
        NSUInteger tw=MIN(pipeline.threadExecutionWidth,pipeline.maxTotalThreadsPerThreadgroup);
        if (!tw) {[enc endEncoding];return 0;}
        [enc dispatchThreads:MTLSizeMake(bx,by,1) threadsPerThreadgroup:MTLSizeMake(tw,1,1)];
        [enc endEncoding];[cmd commit];[cmd waitUntilCompleted];
        if (cmd.status!=MTLCommandBufferStatusCompleted) return 0;
        const uint32_t *flags=errors.contents;
        for(size_t i=0;i<n;i++) if(flags[i]>8u) return 0;
        /* Commit only after all blocks pass; caller's existing staging buffer
         * is unchanged on failure and the original CPU decoder runs instead. */
        for(size_t y=0;y<by;y++) memcpy(dst+y*dp,(const uint8_t*)output.contents+y*outrow,outrow);
        static dispatch_once_t reported;
        dispatch_once(&reported, ^{ MLOG("NXFusion GPU ASTC: packaged upload succeeded; CPU fallback retained"); });
        return 1;
    }
}
