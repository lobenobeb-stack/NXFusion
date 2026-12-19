#include <metal_stdlib>
using namespace metal;
kernel void nx_sample(texture2d_array<float> pixels [[texture(0)]],
                      device uchar4* output [[buffer(0)]], uint3 grid [[thread_position_in_grid]]) {
    constexpr sampler nearest(coord::normalized, filter::nearest, address::clamp_to_edge);
    float4 color = pixels.sample(nearest, (float2(grid.xy)+0.5f)/4.0f, grid.z, level(0));
    output[grid.z*16 + grid.y*4 + grid.x] = uchar4(round(color * 255.0f));
}
