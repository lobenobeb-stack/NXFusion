#ifndef FUSION_METAL_BC_DISPATCH_H
#define FUSION_METAL_BC_DISPATCH_H
// One command per strip. No command or buffer is shared between uploads.
// Included by runtime_metal.mm and embedded into the reviewed .m hook.
static inline int fusion_bc_dispatch(id<MTLCommandQueue> queue, id<MTLComputePipelineState> pipe,
                                     id<MTLBuffer> input, id<MTLBuffer> output, id<MTLBuffer> errors,
                                     FusionBCPlan plan, uint32_t w, uint32_t h, size_t first,
                                     uint32_t fmt, const uint8_t *src, size_t pitch) {
    const size_t rows = fusion_bc_rows(plan, first);
    const size_t flags_size = rows * plan.columns * sizeof(uint32_t);
    if (!rows || !src || !queue || !pipe || !input.contents || !output.contents || !errors.contents ||
        pipe.device != queue.device || input.device != queue.device || output.device != queue.device ||
        errors.device != queue.device || input.length < rows * plan.input_row ||
        output.length < rows * plan.output_row || errors.length < flags_size) return 0;
    const NSUInteger width = MIN(pipe.threadExecutionWidth, pipe.maxTotalThreadsPerThreadgroup);
    if (!width) return 0;
    for (size_t y = 0; y < rows; ++y)
        memcpy((uint8_t *)input.contents + y * plan.input_row, src + (first + y) * pitch, plan.input_row);
    memset(errors.contents, 0xff, flags_size);
    const uint32_t remaining = h - (uint32_t)(first * 4);
    const uint32_t dims[2] = {w, remaining < rows * 4 ? remaining : (uint32_t)(rows * 4)};
    id<MTLCommandBuffer> cmd = [queue commandBuffer];
    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
    if (!enc) return 0;
    cmd.label = @"NXFusion BC to ASTC strip";
    [enc setComputePipelineState:pipe];
    [enc setBuffer:input offset:0 atIndex:0];
    [enc setBuffer:output offset:0 atIndex:1];
    [enc setBuffer:errors offset:0 atIndex:2];
    [enc setBytes:dims length:sizeof(dims) atIndex:3];
    [enc setBytes:&fmt length:sizeof(fmt) atIndex:4];
    // Uniform groups work on older GPUs too. Both kernels guard padded threads.
    [enc dispatchThreadgroups:MTLSizeMake((plan.columns + width - 1) / width, rows, 1)
        threadsPerThreadgroup:MTLSizeMake(width, 1, 1)];
    [enc endEncoding];
    [cmd commit];
    [cmd waitUntilCompleted];
    return cmd.status == MTLCommandBufferStatusCompleted;
}
#endif
