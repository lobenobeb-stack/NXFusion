// Appended to the trusted fast ASTC encoder and shared BC7 decoder by nvn_gpu_patch.
kernel void fusion_nvn_bc7(device const uchar* src [[buffer(0)]],
                           device uchar* dst [[buffer(1)]],
                           device uint* errors [[buffer(2)]],
                           constant uint2& size [[buffer(3)]],
                           constant uint& fmt [[buffer(4)]],
                           uint2 block [[thread_position_in_grid]]) {
    uint2 grid = (size + 3) / 4;
    if (any(block >= grid)) return;
    uint index = block.y * grid.x + block.x;
    uint4 decoded[16];
    if (fmt != 7 || !bc7_single_subset(src + index * 16, decoded)) {
        errors[index] = 256u;
        return;
    }
    uint2 last = min(uint2(4), size - block * 4) - 1;
    uint4 pixels[16];
    for (uint i = 0; i < 16; ++i)
        pixels[i] = decoded[4 * min(i / 4, last.y) + min(i % 4, last.x)];
    uchar encoded[16];
    errors[index] = encode_astc_block(pixels, encoded);
    for (uint i = 0; i < 16; ++i) dst[16 * index + i] = encoded[i];
}
