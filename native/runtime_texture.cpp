#include "runtime_texture.h"
#include "texture_upload.hpp"
#include "parallel_rows.hpp"
#include "nvn_stream.hpp"
#include <cstring>
#include <memory>
#include <new>
struct fx_texture {
    fx_format format=FX_RGBA8; uint32_t srgb=0;
    std::vector<uint8_t> bytes; std::vector<fx_output_level> levels;
};
namespace {
void msg(char* out,size_t n,const char* s){if(out&&n){size_t k=std::min(n-1,std::strlen(s));std::memcpy(out,s,k);out[k]=0;}}
fusion::BC bc(fx_format f){switch(f){case FX_BC1:return fusion::BC::bc1;case FX_BC2:return fusion::BC::bc2;case FX_BC3:return fusion::BC::bc3;case FX_BC4:return fusion::BC::bc4;case FX_BC5:return fusion::BC::bc5;default:throw std::invalid_argument("unsupported input format");}}
}
extern "C" int fx_texture_prepare_workers(const uint8_t* src,size_t size,fx_format f,const fx_input_level* levels,size_t count,const fx_policy* p,unsigned workers,fx_texture** out,char* error,size_t error_size){
    msg(error,error_size,"");if(!out){msg(error,error_size,"missing output handle");return FX_INVALID;}*out=nullptr;
    try{
        if(workers>8||!src||!levels||!p||!count||count>14||p->native_bc>1||p->allow_experimental_astc>1||p->srgb>1||p->max_error>255)throw std::invalid_argument("invalid source or policy");
        const auto fmt=bc(f);const auto chain=fusion::plan_mips(levels[0].width,levels[0].height,fmt,static_cast<uint32_t>(count),std::numeric_limits<size_t>::max());
        size_t end=0;
        // Validate all rows and bounds before allocating; gaps/padding are allowed.
        for(size_t i=0;i<count;i++){
            const auto& in=levels[i];const auto& m=chain.levels[i];auto l=fusion::layout(m.width,m.height,fmt);size_t row=l.bw*fusion::block_bytes(fmt);
            if(in.width!=m.width||in.height!=m.height||in.row_pitch<row||in.offset<end||in.offset>size||row>size-in.offset||(l.bh>1&&in.row_pitch>(size-in.offset-row)/(l.bh-1)))throw std::invalid_argument("invalid mip dimensions, pitch, overlap or source bounds");
            end=in.offset+(l.bh-1)*in.row_pitch+row;
        }
        const bool channels=f==FX_BC4||f==FX_BC5;
        if(channels&&p->srgb)throw std::invalid_argument("BC4/BC5 do not have sRGB formats");
        auto t=std::make_unique<fx_texture>();t->srgb=p->srgb;
        if(p->native_bc){
            if(chain.source_bytes>p->output_budget)throw std::length_error("native BC output exceeds budget");
            t->format=f;t->bytes.resize(chain.source_bytes);
            for(size_t i=0;i<count;i++){
                const auto& m=chain.levels[i];auto l=fusion::layout(m.width,m.height,fmt);size_t row=l.bw*fusion::block_bytes(fmt);
                t->levels.push_back({m.width,m.height,m.source_offset,row,m.source_size});
                for(size_t j=0;j<l.bh;j++)std::memcpy(t->bytes.data()+m.source_offset+j*row,src+levels[i].offset+j*levels[i].row_pitch,row);
            }
        }else{
            // Encode directly from already validated padded source rows. No full
            // compressed staging allocation, and no partial-format mip chain.
            if(p->allow_experimental_astc&&!p->srgb&&!channels){
                size_t total=0;bool fits=true;
                for(const auto& m:chain.levels){auto l=fusion::layout(m.width,m.height,fmt);size_t row=l.bw*16,n=row*l.bh;
                    if(n>p->output_budget-total){fits=false;break;}
                    t->levels.push_back({m.width,m.height,total,row,n});total+=n;
                }
                if(fits){
                    t->bytes.resize(total);bool good=true;
                    for(size_t k=0;k<count&&good;k++){
                        const auto& in=levels[k];const auto& m=t->levels[k];auto l=fusion::layout(m.width,m.height,fmt);
                        for(size_t y=0;y<l.bh&&good;y++)for(size_t x=0;x<l.bw;x++){
                            auto block=fusion::decode_block(src+in.offset+y*in.row_pitch+x*fusion::block_bytes(fmt),fmt);
                            const size_t vw=std::min<size_t>(4,m.width-x*4),vh=std::min<size_t>(4,m.height-y*4);
                            for(size_t j=0;j<4;j++)for(size_t i=0;i<4;i++)block[j*4+i]=block[std::min(j,vh-1)*4+std::min(i,vw-1)];
                            auto enc=fusion::encode_fast(block);
                            if(enc.max_error>p->max_error){good=false;break;}
                            std::copy(enc.bytes.begin(),enc.bytes.end(),t->bytes.begin()+m.offset+y*m.row_pitch+x*16);
                        }
                    }
                    if(good){t->format=FX_ASTC4;*out=t.release();return FX_OK;}
                }
                // Release ASTC capacity before allocating the RGBA fallback.
                std::vector<uint8_t>().swap(t->bytes);t->levels.clear();
            }
            // Decode directly from padded input into the final texture allocation.
            // Single/dual channel BC uses R8/RG8 instead of expanding to RGBA8.
            const size_t bpp=f==FX_BC4?1:f==FX_BC5?2:4;
            t->format=f==FX_BC4?FX_R8:f==FX_BC5?FX_RG8:FX_RGBA8;
            size_t total=0;
            for(const auto& m:chain.levels){size_t row=size_t(m.width)*bpp,n=row*m.height;
                if(n>p->output_budget-total)throw std::length_error("decoded texture exceeds output budget");
                t->levels.push_back({m.width,m.height,total,row,n});total+=n;
            }
            t->bytes.resize(total);
            for(size_t k=0;k<count;k++){
                const auto& in=levels[k];const auto& m=t->levels[k];auto l=fusion::layout(m.width,m.height,fmt);
                fusion::parallel_rows(l.bh,l.bw*l.bh,workers,[&](size_t y) noexcept {
                    for(size_t x=0;x<l.bw;x++){
                        const auto* packed=src+in.offset+y*in.row_pitch+x*fusion::block_bytes(fmt);
                        const size_t vw=std::min<size_t>(4,m.width-x*4),vh=std::min<size_t>(4,m.height-y*4);
                        if(channels){
                            auto* dst=t->bytes.data()+m.offset+y*4*m.row_pitch+x*4*bpp;
                            fusion::decode_channels084(packed,fmt,dst,m.row_pitch,vw,vh);
                        }else if(fmt==fusion::BC::bc3 && vw==4 && vh==4){
                            fusion::bc3_rows(packed,t->bytes.data()+m.offset+y*4*m.row_pitch+x*16,m.row_pitch);
                        }else{
                            auto block=fusion::decode_block(packed,fmt);
                            static_assert(sizeof(fusion::Pixel)==4,"RGBA pixel layout");
                            for(size_t j=0;j<vh;j++){
                                auto pos=m.offset+(y*4+j)*m.row_pitch+x*4*bpp;
                                std::memcpy(t->bytes.data()+pos,block.data()+j*4,vw*4);
                            }
                        }
                    }
                });
            }
        }
        *out=t.release();return FX_OK;
    }catch(const std::length_error& e){msg(error,error_size,e.what());return FX_BUDGET;}
    catch(const std::bad_alloc&){msg(error,error_size,"allocation failed");return FX_BUDGET;}
    catch(const std::invalid_argument& e){msg(error,error_size,e.what());return FX_INVALID;}
    catch(...){msg(error,error_size,"unexpected texture failure");return FX_INTERNAL;}
}
extern "C" int fx_texture_prepare(const uint8_t* src,size_t size,fx_format f,const fx_input_level* levels,size_t count,const fx_policy* p,fx_texture** out,char* error,size_t error_size){
    return fx_texture_prepare_workers(src,size,f,levels,count,p,0,out,error,error_size);
}
extern "C" fx_format fx_texture_format(const fx_texture* t){return t?t->format:FX_RGBA8;}
extern "C" uint32_t fx_texture_srgb(const fx_texture* t){return t?t->srgb:0;}
extern "C" const uint8_t* fx_texture_bytes(const fx_texture* t,size_t* n){if(n)*n=t?t->bytes.size():0;return t?t->bytes.data():nullptr;}
extern "C" const fx_output_level* fx_texture_levels(const fx_texture* t,size_t* n){if(n)*n=t?t->levels.size():0;return t?t->levels.data():nullptr;}
extern "C" void fx_texture_free(fx_texture* t){delete t;}
