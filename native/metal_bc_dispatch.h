#ifndef FUSION_METAL_BC_DISPATCH_H
#define FUSION_METAL_BC_DISPATCH_H
// One command per strip. No command or buffer is shared between uploads.
// Included by runtime_metal.mm and embedded into the reviewed .m hook.
static inline id<MTLCommandBuffer> fusion_bc_submit(id<MTLCommandQueue> queue, id<MTLComputePipelineState> pipe,
                                     id<MTLBuffer> input, id<MTLBuffer> output, id<MTLBuffer> errors,
                                     FusionBCPlan plan, uint32_t w, uint32_t h, size_t first,
                                     uint32_t fmt, const uint8_t *src, size_t pitch, size_t start) {
    if (!fusion_bc_window_valid(plan, w, h, fmt, pitch, first, start)) return nil;
    const size_t rows = fusion_bc_rows(plan, first);
    const size_t stride = plan.columns * sizeof(uint32_t);
    if (!rows || !src || !queue || !pipe || !input.contents || !output.contents || !errors.contents ||
        input == output || input == errors || errors == output ||
        pipe.device != queue.device || input.device != queue.device || output.device != queue.device ||
        errors.device != queue.device || input.length < (start + rows) * plan.input_row ||
        output.length < (start + rows) * plan.output_row || errors.length < (start + rows) * stride)
        return nil;
    const NSUInteger width = MIN(pipe.threadExecutionWidth, pipe.maxTotalThreadsPerThreadgroup);
    if (!width) return nil;
    for (size_t y = 0; y < rows; ++y)
        memcpy((uint8_t *)input.contents + (start + y) * plan.input_row, src + (first + y) * pitch, plan.input_row);
    memset((uint8_t*)errors.contents + start * stride, 0xff, rows * stride);
    const uint32_t remaining = h - (uint32_t)(first * 4);
    const uint32_t dims[2] = {w, remaining < rows * 4 ? remaining : (uint32_t)(rows * 4)};
    id<MTLCommandBuffer> cmd = [queue commandBuffer];
    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
    if (!enc) return nil;
    cmd.label = @"NXFusion BC to ASTC strip";
    [enc setComputePipelineState:pipe];
    [enc setBuffer:input offset:start * plan.input_row atIndex:0];
    [enc setBuffer:output offset:start * plan.output_row atIndex:1];
    [enc setBuffer:errors offset:start * stride atIndex:2];
    [enc setBytes:dims length:sizeof(dims) atIndex:3];
    [enc setBytes:&fmt length:sizeof(fmt) atIndex:4];
    // Uniform groups work on older GPUs too. Both kernels guard padded threads.
    [enc dispatchThreadgroups:MTLSizeMake((plan.columns + width - 1) / width, rows, 1)
        threadsPerThreadgroup:MTLSizeMake(width, 1, 1)];
    [enc endEncoding];
    [cmd commit];
    return cmd;
}

static inline int fusion_bc_completed(id<MTLCommandBuffer> cmd) {
    [cmd waitUntilCompleted];
    return cmd.status == MTLCommandBufferStatusCompleted;
}

static inline int fusion_bc_dispatch(id<MTLCommandQueue> queue, id<MTLComputePipelineState> pipe,
                                     id<MTLBuffer> input, id<MTLBuffer> output, id<MTLBuffer> errors,
                                     FusionBCPlan plan, uint32_t w, uint32_t h, size_t first,
                                     uint32_t fmt, const uint8_t *src, size_t pitch) {
    return fusion_bc_completed(fusion_bc_submit(queue, pipe, input, output, errors, plan,
                                                 w, h, first, fmt, src, pitch, 0));
}

// The caller owns the validated buffers and source for the duration of this
// call. Only publish a completed strip. Drain every submitted command on error
// before returning to the CPU fallback, even if the next encoder failed.
typedef void (^FusionBCPublish)(const uint8_t *bytes, size_t first, size_t rows);
static inline int fusion_bc_stream(id<MTLCommandQueue> queue, id<MTLComputePipelineState> pipe,
    id<MTLBuffer> input, id<MTLBuffer> output, id<MTLBuffer> errors, FusionBCPlan plan,
    uint32_t w, uint32_t h, uint32_t fmt, const uint8_t *src, size_t pitch,
    uint32_t limit, uint32_t pf, FusionBCRepair repair, FusionBCPublish publish) {
    if (!publish || !fusion_bc_window_valid(plan, w, h, fmt, pitch, 0, 0)) return 0;
    const unsigned windows = fusion_bc_windows(&plan);
    const size_t step = plan.rows_per_strip;
    const size_t count = (plan.rows + step - 1) / step;
    id<MTLCommandBuffer> pending[2] = {nil, nil};
    size_t submitted = 0, finished = 0;
    int ok = 1;
    while (finished < count && ok) {
        @autoreleasepool {
            while (submitted < count && submitted - finished < windows) {
                const unsigned slot = submitted % windows;
                pending[slot] = fusion_bc_submit(queue, pipe, input, output, errors, plan, w, h,
                                                  submitted * step, fmt, src, pitch, slot * step);
                if (!pending[slot]) { ok = 0; break; }
                ++submitted;
            }
            if (!ok) break;
            const unsigned slot = finished % windows;
            const size_t first = finished * step, rows = fusion_bc_rows(plan, first);
            const size_t start = slot * step;
            ok = fusion_bc_completed(pending[slot]);
            pending[slot] = nil;
            ++finished;
            if (!ok) break;
            const uint32_t *flags = (const uint32_t *)errors.contents + start * plan.columns;
            const uint8_t *in = (const uint8_t *)input.contents + start * plan.input_row;
            uint8_t *out = (uint8_t *)output.contents + start * plan.output_row;
            if (!fusion_bc_validate(flags, rows * plan.columns, limit, pf, fmt == 1 ? 8 : 16, in, out, repair)) {
                ok = 0;
                break;
            }
            publish(out, first, rows);
        }
    }
    for (unsigned slot = 0; slot < windows; ++slot)
        if (pending[slot]) [pending[slot] waitUntilCompleted];
    return ok;
}
#endif
