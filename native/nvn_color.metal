#include <metal_stdlib>
using namespace metal;

vertex float4 fusion_nvn_triangle(uint id [[vertex_id]]) {
    constexpr float2 vertices[] = {float2(-1,-1),float2(3,-1),float2(-1,3)};
    return float4(vertices[id],0,1);
}

// Source origin in mip texels, mip index and packed three-bit RGBA selectors.
// Coordinates come from destination pixel centers, so cropped copies need no
// interpolation of vertex texture coordinates.
fragment float4 fusion_nvn_color(float4 pixel [[position]],
                                 texture2d<float> source [[texture(0)]],
                                 sampler nearestSampler [[sampler(0)]],
                                 constant uint4& params [[buffer(0)]]) {
    const uint mip = params.z;
    float2 size = float2(source.get_width(mip), source.get_height(mip));
    float2 uv = (float2(params.xy) + pixel.xy) / size;
    float4 value = source.sample(nearestSampler, uv, level(float(mip)));
    const float channels[] = {value.r, value.g, value.b, value.a, 0.0f, 1.0f};
    float4 result;
    for (uint c = 0; c < 4; ++c)
        result[c] = channels[min((params.w >> (c * 3)) & 7u, 5u)];
    return result;
}

struct FusionNvnVertexOut {
    float4 position [[position]];
    float2 uv;
};

vertex FusionNvnVertexOut fusion_nvn_indexed_vertex(
    uint id [[vertex_id]], constant float4* vertices [[buffer(0)]],
    constant float& depth [[buffer(1)]]) {
    float4 v=vertices[id];
    FusionNvnVertexOut out;
    out.position=float4(v.xy,depth,1.0f);
    out.uv=v.zw;
    return out;
}

fragment float4 fusion_nvn_indexed_color(
    FusionNvnVertexOut in [[stage_in]], texture2d<float> source [[texture(0)]],
    sampler nearestSampler [[sampler(0)]], constant uint2& params [[buffer(0)]]) {
    float4 value=source.sample(nearestSampler,in.uv,level(float(params.x)));
    const float channels[]={value.r,value.g,value.b,value.a,0.0f,1.0f};
    float4 result;
    for (uint c=0;c<4;++c)
        result[c]=channels[min((params.y>>(c*3))&7u,5u)];
    return result;
}
