#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "metal_upload.hpp"
#import "runtime_metal.h"
#import "metal_cached_texture092.h"
#import "metal_cache091.h"
#include <iostream>
#include <chrono>
#include <cstring>
#include <random>
#include <simd/simd.h>
static void require(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
static unsigned sample_error(id<MTLDevice> dev,id<MTLCommandQueue> q,id<MTLComputePipelineState> pipe,id<MTLTexture> tex,const fusion::AdaptiveTexture& rgba){
    auto plan=fusion::upload_plan(rgba,rgba.bytes.size());unsigned worst=0;
    for(uint32_t level=0;level<plan.size();level++){
        const auto& m=plan[level];id<MTLBuffer> buffer=[dev newBufferWithLength:m.bytes options:MTLResourceStorageModeShared];require(buffer!=nil,"sample buffer failed");
        id<MTLCommandBuffer> cmd=[q commandBuffer];require(cmd!=nil,"command buffer failed");id<MTLComputeCommandEncoder> enc=[cmd computeCommandEncoder];require(enc!=nil,"compute encoder failed");
        simd_uint2 dims={m.width,m.height};[enc setComputePipelineState:pipe];[enc setTexture:tex atIndex:0];[enc setBuffer:buffer offset:0 atIndex:0];[enc setBytes:&dims length:sizeof(dims) atIndex:1];[enc setBytes:&level length:sizeof(level) atIndex:2];
        [enc dispatchThreads:MTLSizeMake(m.width,m.height,1) threadsPerThreadgroup:MTLSizeMake(8,8,1)];[enc endEncoding];[cmd commit];[cmd waitUntilCompleted];require(cmd.status==MTLCommandBufferStatusCompleted,"GPU sampling failed");
        auto data=static_cast<const uint8_t*>(buffer.contents);for(size_t i=0;i<m.bytes;i++)worst=std::max(worst,unsigned(std::abs(int(data[i])-int(rgba.bytes[m.offset+i]))));
    }return worst;
}
// Exercise the same texture, queue and readback code as a first use on iOS.
// A deterministic byte-address oracle supplies odd sizes, padding and two layouts.
static void stream_stress(id<MTLDevice> dev, id<MTLCommandQueue> queue, id<MTLComputePipelineState> sample) {
    constexpr size_t width = 513, height = 259, columns = 34, blockHeight = 4;
    constexpr size_t blockRows = (height+3)/4, blockCols = (width+3)/4;
    constexpr unsigned iterations = 120;
    const fusion::TiledMip mip{width,height,13,columns,blockHeight};
    std::vector<uint8_t> storage[2];
    std::vector<uint8_t> compressed(blockRows * blockCols * 16);
    std::mt19937 rng(4187);
    for (auto& x : compressed) x = uint8_t(rng());
    const auto rgba = fusion::exact_rgba_texture(compressed,width,height,fusion::BC::bc3,1,width*height*4);
    for (size_t layout=0; layout<2; ++layout) {
        auto& bytes = storage[layout];
        const size_t groups = (blockRows+8*blockHeight-1)/(8*blockHeight);
        bytes.resize(mip.offset+groups*columns*blockHeight*512, 0xad);
        for (size_t row=0; row<blockRows; ++row) for (size_t col=0; col<blockCols; ++col) {
            const size_t tile = ((row/(8*blockHeight))*columns+col/4)*blockHeight + row/8%blockHeight;
            const size_t within = layout ? (row&4)*32 + (col&1)*64 + (row&3)*16
                                         : (row&6)*32 + (col&1)*32 + (row&1)*16;
            const size_t at = mip.offset+tile*512+(col&2)*128+within;
            require(at+16<=bytes.size(), "fixture layout overflow");
            std::memcpy(bytes.data()+at,compressed.data()+(row*blockCols+col)*16,16);
        }
    }
    using Clock = std::chrono::steady_clock;
    std::array<long long,iterations> times{};
    const auto before = dev.currentAllocatedSize;
    size_t peak = before;
    for (unsigned i=0; i<iterations; ++i) {
        @autoreleasepool {
            const auto& bytes = storage[i%2];
            const auto order = i%2 ? fusion::GobOrder::nvn2 : fusion::GobOrder::nvn;
            // Cap staging below the 134160 bytes needed to linearize this texture.
            const size_t budget = width*4*(i%3==0 ? 4 : 32);
            unsigned route = 0;
            NSError* error = nil;
            const auto start = Clock::now();
            auto texture = fusion::metal_nvn_texture(dev,queue,nil,bytes.data(),bytes.size(),order,
                FX_BC3,&mip,1,width*height*4,budget,NO,0,NO,NO,&route,&error);
            require(texture && !error && route==1, "repeated low-memory BC3 upload failed");
            require(sample_error(dev,queue,sample,texture,rgba)<=1, "repeated BC3 readback mismatch");
            times[i] = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
            peak = std::max(peak, size_t(dev.currentAllocatedSize));
        }
    }
    std::sort(times.begin(), times.end());
    std::cout << "NVN stream samples=" << iterations << " p50_ns=" << times[59]
              << " p95_ns=" << times[113] << " max_ns=" << times.back()
              << " metal_before=" << before << " metal_sample_peak=" << peak
              << " metal_after=" << dev.currentAllocatedSize << '\n';
}

int main(int argc,char** argv){@autoreleasepool{try{
    id<MTLDevice> dev=MTLCreateSystemDefaultDevice();require(dev!=nil,"no Metal GPU");require([dev supportsFamily:MTLGPUFamilyApple3],"Apple GPU required for this test");id<MTLCommandQueue> q=[dev newCommandQueue];require(q!=nil,"no queue");
    NSString* source=@"#include <metal_stdlib>\nusing namespace metal;\nkernel void sample_mip(texture2d<float,access::sample> t [[texture(0)]],device uchar4* out [[buffer(0)]],constant uint2& dims [[buffer(1)]],constant uint& mip [[buffer(2)]],uint2 p [[thread_position_in_grid]]) { if(any(p>=dims))return; constexpr sampler s(coord::normalized,address::clamp_to_edge,filter::nearest,mip_filter::nearest); float4 v=t.sample(s,(float2(p)+0.5)/float2(dims),level(float(mip)));out[p.y*dims.x+p.x]=uchar4(round(clamp(v,0.0f,1.0f)*255.0f)); }";
    NSError* error=nil;id<MTLLibrary> lib=[dev newLibraryWithSource:source options:nil error:&error];if(!lib){std::cerr<<error.localizedDescription.UTF8String<<'\n';throw std::runtime_error("sample shader compile failed");}
    id<MTLFunction> fn=[lib newFunctionWithName:@"sample_mip"];require(fn!=nil,"sample shader missing");id<MTLComputePipelineState> pipe=[dev newComputePipelineStateWithFunction:fn error:&error];require(pipe!=nil,"sample pipeline failed");require(pipe.maxTotalThreadsPerThreadgroup>=64,"threadgroup too small");
    require(argc==2,"pass trusted astc_fast.metal source path");
    NSString* fusedSource=[NSString stringWithContentsOfFile:[NSString stringWithUTF8String:argv[1]] encoding:NSUTF8StringEncoding error:&error];require(fusedSource!=nil,"fused source missing");
    id<MTLLibrary> fusedLib=[dev newLibraryWithSource:fusedSource options:nil error:&error];require(fusedLib!=nil,"fused library compilation failed");
    id<MTLFunction> fusedFn=[fusedLib newFunctionWithName:@"fusion_bc_astc_fast"];require(fusedFn!=nil,"fused function missing");
    id<MTLComputePipelineState> fused=[dev newComputePipelineStateWithFunction:fusedFn error:&error];require(fused!=nil,"fused pipeline missing");
    for(auto fmt:{fusion::BC::bc1,fusion::BC::bc2,fusion::BC::bc3}){
        auto plan=fusion::plan_mips(5,7,fmt,3,1024);std::vector<uint8_t> src(plan.source_bytes,0);size_t step=fusion::block_bytes(fmt);
        for(size_t i=0;i<src.size();i+=step){size_t off=i+(fmt==fusion::BC::bc1?0:8);src[off]=255;src[off+1]=255;for(size_t j=4;j<8;j++)src[off+j]=0xe4;if(fmt==fusion::BC::bc2)std::fill_n(src.data()+i,8,255);if(fmt==fusion::BC::bc3){src[i]=255;src[i+1]=255;}}
        auto rgba=fusion::exact_rgba_texture(src,5,7,fmt,3,1024);auto rt=fusion::upload_linear_texture(dev,rgba,1024);require(sample_error(dev,q,pipe,rt,rgba)<=1,"RGBA upload sampling mismatch");
        std::vector<fx_input_level> input;for(const auto& m:plan.levels){auto l=fusion::layout(m.width,m.height,fmt);input.push_back({m.width,m.height,m.source_offset,l.bw*fusion::block_bytes(fmt)});}
        enum fx_format code=fmt==fusion::BC::bc1?FX_BC1:fmt==fusion::BC::bc2?FX_BC2:FX_BC3;NSError* bridgeError=nil;
        auto bridge=fx_metal_texture(dev,src.data(),src.size(),code,input.data(),input.size(),1024,1024,NO,NO,2,&bridgeError);
        require(bridge!=nil,"runtime bridge failed");require(sample_error(dev,q,pipe,bridge,rgba)<=2,"runtime bridge sample mismatch");
        // Padded source pitches and gaps. A complete chain must sample correctly.
        std::vector<uint8_t> padded;std::vector<fx_input_level> paddedLevels;
        for(const auto& m:plan.levels){auto l=fusion::layout(m.width,m.height,fmt);size_t row=l.bw*step,offset=padded.size()+5,pitch=row+7;padded.resize(offset+pitch*l.bh,0xcd);
            for(size_t y=0;y<l.bh;y++)std::copy_n(src.data()+m.source_offset+y*row,row,padded.data()+offset+y*pitch);
            paddedLevels.push_back({m.width,m.height,offset,pitch});}
        unsigned route=0;auto gpu=fx_metal_texture_gpu(dev,q,fused,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,YES,&route,&bridgeError);
        require(gpu!=nil,"GPU bridge or fallback failed");require(route==(dev.supportsBCTextureCompression?1u:2u),"expected capability-selected route not taken");require(sample_error(dev,q,pipe,gpu,rgba)<=2,"GPU bridge sampling mismatch");
        if(dev.supportsBCTextureCompression){
            MTLPixelFormat expected=code==FX_BC1?MTLPixelFormatBC1_RGBA:code==FX_BC2?MTLPixelFormatBC2_RGBA:MTLPixelFormatBC3_RGBA;
            require(gpu.pixelFormat==expected,"native BC format mismatch");
        }else require(gpu.pixelFormat==MTLPixelFormatASTC_4x4_LDR,"automatic ASTC format mismatch");
        auto noPipeline=fx_metal_texture_gpu_policy(dev,q,nil,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,YES,NO,&route,&bridgeError);
        require(noPipeline!=nil&&route==1&&noPipeline.pixelFormat==MTLPixelFormatRGBA8Unorm&&bridgeError==nil,"missing pipeline CPU fallback failed");
        require(sample_error(dev,q,pipe,noPipeline,rgba)<=1,"missing pipeline sampling mismatch");
        auto fallback=fx_metal_texture_gpu(dev,q,fused,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,0,NO,2,YES,&route,&bridgeError);
        require(fallback!=nil&&route==1,"scratch budget fallback failed");require(sample_error(dev,q,pipe,fallback,rgba)<=2,"budget fallback sampling mismatch");
        // Force the older-device route even on a Mac with hardware BC support.
        auto forced=fx_metal_texture_gpu_policy(dev,q,fused,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,YES,NO,&route,&bridgeError);
        require(forced!=nil&&route==2&&forced.pixelFormat==MTLPixelFormatASTC_4x4_LDR,"forced ASTC route failed");
        require(sample_error(dev,q,pipe,forced,rgba)<=2,"forced ASTC sample mismatch");
        auto exact=fx_metal_texture_gpu_policy(dev,q,fused,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,0,NO,2,YES,NO,&route,&bridgeError);
        require(exact!=nil&&route==1&&exact.pixelFormat==MTLPixelFormatRGBA8Unorm,"forced CPU budget fallback failed");
        require(sample_error(dev,q,pipe,exact,rgba)<=1,"forced CPU sample mismatch");
        auto disabled=fx_metal_texture_gpu_policy(dev,q,fused,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,NO,NO,&route,&bridgeError);
        require(disabled!=nil&&route==1&&disabled.pixelFormat==MTLPixelFormatRGBA8Unorm,"disabled GPU fallback failed");
        require(sample_error(dev,q,pipe,disabled,rgba)<=1,"disabled GPU sample mismatch");
        // A fresh private directory per format makes cold/warm assertions repeatable.
        NSURL* cacheDir=[NSURL fileURLWithPath:[NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString] isDirectory:YES];
        unsigned cacheRoute=0;
        // The driver can decline binary archive storage or reload.
        // The dedicated archive validation remains strict about disk hits.
        auto checkCached = [&](NSURL* directory) {
            auto cached=fx_cached_texture092(dev,q,fusedSource,directory,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,YES,NO,&route,&cacheRoute,&bridgeError);
            std::cout<<"Cached ASTC texture route="<<route<<", pipeline cache route="<<cacheRoute<<'\n';
            require(cached!=nil&&route==2&&bridgeError==nil,"cached ASTC GPU route failed");
            require(sample_error(dev,q,pipe,cached,rgba)<=2,"cached ASTC sampling mismatch");
        };
        checkCached(cacheDir);
        require(cacheRoute==0||cacheRoute==1,"unexpected cold pipeline cache route");
        checkCached(cacheDir);
        require(cacheRoute==3,"resident cache hit required");
        fx_clear_compute_cache();
        checkCached(cacheDir);
        require(cacheRoute<=2,"unexpected cache route after resident clear");
        if(cacheRoute!=2) std::cout<<"Disk archive hit not verified on this device; GPU output verified\n";
        NSURL* unavailable=[NSURL URLWithString:@"https://invalid.invalid/nxfusion-test-cache"];
        fx_clear_compute_cache();
        checkCached(unavailable);
        require(cacheRoute==0,"non-file URL unexpectedly stored a disk archive");
        checkCached(unavailable);
        require(cacheRoute==3,"resident caching must work without disk");
        auto invalid=fx_cached_texture092(dev,q,@"not valid Metal source",cacheDir,padded.data(),padded.size(),code,paddedLevels.data(),paddedLevels.size(),1024,1024,NO,2,YES,NO,&route,&cacheRoute,&bridgeError);
        require(invalid!=nil&&route==1&&cacheRoute==0&&bridgeError==nil&&invalid.pixelFormat==MTLPixelFormatRGBA8Unorm,"invalid shader must fall back to CPU");
        require(sample_error(dev,q,pipe,invalid,rgba)<=1,"cached bridge CPU fallback mismatch");
        if ([NSFileManager.defaultManager fileExistsAtPath:cacheDir.path])
            require([NSFileManager.defaultManager removeItemAtURL:cacheDir error:nullptr],"cache fixture cleanup failed");
        auto astc=fusion::adaptive_texture(src,5,7,fmt,3,1024,2);require(astc.storage==fusion::TextureStorage::astc4x4,"fixture did not encode ASTC");auto at=fusion::upload_linear_texture(dev,astc,1024,true);unsigned errorValue=sample_error(dev,q,pipe,at,rgba);std::cout<<"ASTC mip-chain actual GPU sample max error: "<<errorValue<<'\n';require(errorValue<=2,"ASTC sampling exceeded threshold");
    }
    // Two 64-block windows, nine submissions and a clipped last row.
    {
        constexpr unsigned w = 253, h = 35;
        const fx_input_level level{w,h,0,512};
        std::vector<uint8_t> bc(512*9,0);
        for (size_t offset=0;offset<bc.size();offset+=8) {
            const uint16_t colors[] = {0xf800,0x07e0,0x001f};
            const auto color = colors[(offset/8)%3];
            bc[offset]=uint8_t(color);
            bc[offset+1]=uint8_t(color>>8);
        }
        auto expected = fusion::exact_rgba_texture(bc,w,h,fusion::BC::bc1,1,w*h*4);
        unsigned route=0;
        auto texture=fx_metal_texture_gpu_policy(dev,q,fused,bc.data(),bc.size(),FX_BC1,
            &level,1,w*h*4,2*64*28,NO,1,YES,NO,&route,&error);
        require(texture && route==2 && !error, "two-window GPU route failed");
        require(sample_error(dev,q,pipe,texture,expected)<=1,"GPU strip window reuse mismatch");
    }
    // A non-uniform, single-GOB BC1 fixture with a partial last row. Force
    // one-row GPU dispatches, then reduce the budget by one byte to exercise
    // the exact CPU fallback on the same tiled input.
    for (auto order : {fusion::GobOrder::nvn, fusion::GobOrder::nvn2}) {
        const fusion::TiledMip level{21,27,0,1,1};
        std::vector<uint8_t> storage(512, 0xcd), packed(6 * 7 * 8, 0);
        for (size_t y = 0; y < 7; ++y) {
            for (size_t x = 0; x < 6; ++x) {
                const size_t byte = x * 8;
                const size_t offset = (byte & 32) * 8 + (byte & 15) +
                    (order == fusion::GobOrder::nvn2 ?
                        (byte & 16) * 4 + (y & 4) * 32 + (y & 3) * 16 :
                        (byte & 16) * 2 + (y & 6) * 32 + (y & 1) * 16);
                const uint16_t colors[] = {0xf800, 0x07e0, 0x001f};
                const auto color = colors[(x + y) % 3];
                auto* block = packed.data() + y * 48 + byte;
                block[0] = uint8_t(color);
                block[1] = uint8_t(color >> 8);
                std::copy_n(block, 8, storage.data() + offset);
            }
        }
        auto rgba = fusion::exact_rgba_texture(packed, 21, 27, fusion::BC::bc1, 1, 4096);
        for (bool native : {false, true}) {
            const bool useBC = native && dev.supportsBCTextureCompression;
            const size_t minimum = useBC ? 48 : 21*4*4;
            for (size_t budget : {minimum, minimum-1}) {
                unsigned route = 99;
                NSError* uploadError = nil;
                auto texture = fusion::metal_nvn_texture(dev,q,nil,storage.data(),storage.size(),
                    order,FX_BC1,&level,1,4096,budget,NO,0,NO,native,&route,&uploadError);
                if (budget < minimum) {
                    require(!texture && uploadError && route == 0, "undersized staging accepted");
                } else {
                    require(texture && !uploadError && route == 1, "NVN streaming upload failed");
                    require(texture.pixelFormat == (useBC ? MTLPixelFormatBC1_RGBA : MTLPixelFormatRGBA8Unorm),
                            "unexpected streaming storage");
                    require(sample_error(dev,q,pipe,texture,rgba) <= 1, "streamed texture mismatch");
                }
            }
        }
        for (size_t row_budget : {168u, 167u}) {
            unsigned route = 0;
            NSError* uploadError = nil;
            auto texture = fusion::metal_nvn_texture(dev, q, fused, storage.data(), storage.size(),
                order, FX_BC1, &level, 1, 4096, packed.size() + row_budget, NO, 1, YES, NO,
                &route, &uploadError);
            require(texture && !uploadError && route == (row_budget == 168 ? 2u : 1u),
                    "unexpected NVN strip route");
            require(sample_error(dev,q,pipe,texture,rgba) <= 1, "tiled texture sampling mismatch");
        }
    }
    // Multi-strip, odd-sized and padded BC1-5 mip chains: sample the exact fallback
    // on a real GPU, including compact R8 and RG8 and the last clipped strip.
    for(auto fmt:{fusion::BC::bc1,fusion::BC::bc2,fusion::BC::bc3,fusion::BC::bc4,fusion::BC::bc5}){
        constexpr uint32_t w=67,h=69,n=4;constexpr size_t budget=1024*1024;
        auto plan=fusion::plan_mips(w,h,fmt,n,budget);
        std::vector<uint8_t> tight(plan.source_bytes);for(size_t k=0;k<tight.size();k++)tight[k]=uint8_t((k*73+19)&255);
        std::vector<uint8_t> padded;std::vector<fx_input_level> input;std::vector<fusion::TextureLevel> referenceLevels;
        for(const auto& m:plan.levels){
            auto l=fusion::layout(m.width,m.height,fmt);size_t row=l.bw*fusion::block_bytes(fmt),off=padded.size()+5,pitch=row+7;
            padded.resize(off+pitch*l.bh,0xcd);
            for(size_t j=0;j<l.bh;j++)std::copy_n(tight.data()+m.source_offset+j*row,row,padded.data()+off+j*pitch);
            input.push_back({m.width,m.height,off,pitch});referenceLevels.push_back({m.width,m.height,m.decoded_offset,m.decoded_size});
        }
        fusion::AdaptiveTexture rgba={fusion::TextureStorage::rgba8,std::move(referenceLevels),fusion::decode_mips(tight,w,h,fmt,n,budget),0};
        fx_format code=fmt==fusion::BC::bc1?FX_BC1:fmt==fusion::BC::bc2?FX_BC2:fmt==fusion::BC::bc3?FX_BC3:fmt==fusion::BC::bc4?FX_BC4:FX_BC5;
        MTLPixelFormat expected=code==FX_BC4?MTLPixelFormatR8Unorm:code==FX_BC5?MTLPixelFormatRG8Unorm:MTLPixelFormatRGBA8Unorm;
        unsigned route=0;NSError* stripError=nil;
        auto tex=fx_metal_texture_gpu_policy(dev,q,nil,padded.data(),padded.size(),code,input.data(),input.size(),budget,0,NO,0,NO,NO,&route,&stripError);
        require(tex!=nil&&route==1&&tex.pixelFormat==expected&&stripError==nil,"strip fallback format or upload failed");
        require(sample_error(dev,q,pipe,tex,rgba)<=1,"multi-strip CPU fallback sample mismatch");
        auto rejected=fx_metal_texture_gpu_policy(dev,q,nil,padded.data(),padded.size(),code,input.data(),input.size(),1,0,NO,0,NO,NO,&route,&stripError);
        require(rejected==nil&&route==0&&stripError!=nil,"strip total budget not enforced");
    }
    stream_stress(dev,q,pipe);
    std::cout<<"Multi-strip BC1-5 GPU sampling passed\n";
    std::cout<<"Metal upload and mip sampling passed (synthetic textures only)\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}}}
