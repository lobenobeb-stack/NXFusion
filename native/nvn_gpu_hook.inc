/* Opt-in packaged upload only. The caller submits the blit after this returns.
 * On failure the original decoder rewrites the entire slice, including any
 * strips completed before a later error. The regular copy path is untouched. */
static int fusion_gpu_bc_upload(uint32_t pf, const uint8_t *src, size_t sp,
                                 uint32_t w, uint32_t h, uint8_t *dst, size_t dp,
                                 size_t src_bytes, size_t dst_bytes) {
    const char *enable = getenv("DM_FUSION_GPU_ASTC");
    if (!enable || strcmp(enable, "1") || !src || !dst) return 0;
    const uint32_t fmt = pf == 130 ? 1 : pf == 132 ? 2 : pf == 134 ? 3 : pf == 152 ? 7 : 0;
    if (!fmt || bc_soft_target(pf, NULL) != 204 || !g_dev ||
        ![g_dev supportsFamily:MTLGPUFamilyApple3] || g_dev.supportsBCTextureCompression) return 0;
    const size_t block_bytes = fmt == 1 ? 8 : 16;
    FusionBCPlan plan;
    // pkg_upload_ owns full pitched slices. Check arithmetic before walking either.
    if (!fusion_bc_plan(&plan, w, h, block_bytes, sp, src_bytes, dp, dst_bytes,
                        4u * 1024u * 1024u, g_dev.maxBufferLength) || plan.columns * plan.rows < 1024) return 0;
    @autoreleasepool {
        static id<MTLDevice> device;
        static id<MTLCommandQueue> queue;
        static id<MTLComputePipelineState> bc123, bc7;
        static dispatch_once_t once;
        dispatch_once(&once, ^{
            device = g_dev;
            NSError *error = nil;
            id<MTLLibrary> lib = [device newLibraryWithSource:FUSION_SHADER_SOURCE options:nil error:&error];
            id<MTLFunction> fn = [lib newFunctionWithName:@"fusion_bc_astc_fast"];
            if (fn) bc123 = [device newComputePipelineStateWithFunction:fn error:&error];
            fn = [lib newFunctionWithName:@"fusion_nvn_bc7"];
            if (fn) bc7 = [device newComputePipelineStateWithFunction:fn error:&error];
            if (bc123 || bc7) queue = [device newCommandQueue];
            if (!bc123 || !bc7 || !queue) MLOG("NXFusion ASTC pipeline unavailable: %s",
                                              error.localizedDescription.UTF8String ?: "missing Metal resource");
        });
        id<MTLComputePipelineState> pipe = fmt == 7 ? bc7 : bc123;
        if (device != g_dev || !queue || !pipe) return 0;
        const size_t capacity = plan.rows_per_strip * plan.columns;
        id<MTLBuffer> input = [device newBufferWithLength:capacity * block_bytes options:MTLResourceStorageModeShared];
        id<MTLBuffer> output = [device newBufferWithLength:capacity * 16 options:MTLResourceStorageModeShared];
        id<MTLBuffer> errors = [device newBufferWithLength:capacity * sizeof(uint32_t) options:MTLResourceStorageModeShared];
        if (!input || !output || !errors) return 0;
        for (size_t first = 0; first < plan.rows; first += plan.rows_per_strip) {
            @autoreleasepool {
                const size_t rows = fusion_bc_rows(plan, first);
                if (!fusion_bc_dispatch(queue, pipe, input, output, errors, plan, w, h, first, fmt, src, sp) ||
                    !fusion_bc_validate(errors.contents, rows * plan.columns, 8, pf, block_bytes,
                                        input.contents, output.contents, bc_soft_out_block)) {
                    static dispatch_once_t failed;
                    dispatch_once(&failed, ^{
                        MLOG("NXFusion ASTC command or output invalid at block row %zu (%ux%u, format %u), using CPU", first, w, h, pf);
                    });
                    return 0;
                }
                for (size_t y = 0; y < rows; ++y)
                    memcpy(dst + (first + y) * dp, (const uint8_t *)output.contents + y * plan.output_row, plan.output_row);
            }
        }
        static dispatch_once_t reported;
        dispatch_once(&reported, ^{ MLOG("NXFusion GPU ASTC: packaged upload succeeded; CPU fallback retained"); });
        return 1;
    }
}
