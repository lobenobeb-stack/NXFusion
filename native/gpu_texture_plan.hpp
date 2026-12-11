#pragma once
#include "texture_chain.hpp"
#include "runtime_texture.h"
#include <limits>
namespace fusion {
// One level at a time: compressed input, ASTC output and uint32 error per block.
// Budget is logical buffer payload, not a guarantee of driver allocation size.
struct GpuLevel {uint32_t w,h;size_t source_offset,source_pitch,source_row,rows,input_bytes,astc_bytes,error_bytes;};
struct GpuPlan {std::vector<GpuLevel> levels;size_t texture_bytes=0,peak_scratch=0;};
inline GpuPlan gpu_plan(size_t source_size,fx_format f,const fx_input_level* levels,size_t count,size_t output_budget,size_t scratch_budget){
    if(!levels||!count||count>14)throw std::invalid_argument("invalid mip list");
    BC format=f==FX_BC1?BC::bc1:f==FX_BC2?BC::bc2:f==FX_BC3?BC::bc3:throw std::invalid_argument("GPU path only supports BC1-3");
    auto chain=plan_mips(levels[0].width,levels[0].height,format,static_cast<uint32_t>(count),std::numeric_limits<size_t>::max());
    GpuPlan p;size_t end=0;
    for(size_t i=0;i<count;i++){
        const auto& m=chain.levels[i];const auto& in=levels[i];auto l=layout(m.width,m.height,format);
        const size_t row=l.bw*block_bytes(format),n=l.bw*l.bh;
        if(in.width!=m.width||in.height!=m.height||in.offset<end||in.offset>source_size||in.row_pitch<row||row>source_size-in.offset||(l.bh>1&&in.row_pitch>(source_size-in.offset-row)/(l.bh-1)))throw std::invalid_argument("invalid source level bounds or pitch");
        end=in.offset+(l.bh-1)*in.row_pitch+row;
        const size_t astc=n*16,errors=n*sizeof(uint32_t),scratch=l.compressed+astc+errors;
        if(astc>output_budget-p.texture_bytes||scratch>scratch_budget)throw std::length_error("GPU conversion budget exceeded");
        p.texture_bytes+=astc;p.peak_scratch=std::max(p.peak_scratch,scratch);
        p.levels.push_back({m.width,m.height,in.offset,in.row_pitch,row,l.bh,l.compressed,astc,errors});
    }
    return p;
}
}
