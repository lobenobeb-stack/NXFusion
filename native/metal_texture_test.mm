// Apple-only validation harness for the existing experimental Metal kernels.
// This is not loaded into the game runtime. Run only on an actual Metal device.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "texture_chain.hpp"
#include "astc_fast.hpp"
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <simd/simd.h>
static void require(bool ok,const char* reason){if(!ok)throw std::runtime_error(reason);}
static id<MTLComputePipelineState> pipeline(id<MTLDevice> dev,const char* path,NSString* name){
    NSError* err=nil;NSString* text=[NSString stringWithContentsOfFile:[NSString stringWithUTF8String:path] encoding:NSUTF8StringEncoding error:&err];
    require(text!=nil,"cannot read shader source");
    id<MTLLibrary> lib=[dev newLibraryWithSource:text options:nil error:&err];
    if(!lib){std::cerr<<err.localizedDescription.UTF8String<<'\n';throw std::runtime_error("Metal compile failed");}
    id<MTLFunction> fn=[lib newFunctionWithName:name];require(fn!=nil,"missing kernel");
    id<MTLComputePipelineState> p=[dev newComputePipelineStateWithFunction:fn error:&err];require(p!=nil,"pipeline creation failed");return p;
}
static void submit(id<MTLCommandQueue> q,id<MTLComputePipelineState> p,NSUInteger w,NSUInteger h,void (^bind)(id<MTLComputeCommandEncoder>)){
    id<MTLCommandBuffer> cmd=[q commandBuffer];require(cmd!=nil,"command buffer failed");
    id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];require(e!=nil,"encoder failed");
    [e setComputePipelineState:p];bind(e);
    const NSUInteger threads=std::min<NSUInteger>(p.maxTotalThreadsPerThreadgroup,16);require(threads!=0,"invalid threadgroup");
    [e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(threads,1,1)];[e endEncoding];[cmd commit];[cmd waitUntilCompleted];
    require(cmd.status==MTLCommandBufferStatusCompleted,"GPU dispatch failed");
}
int main(int argc,const char** argv){@autoreleasepool{try{
    require(argc==3||argc==4,"usage: metal_texture_test bc_decode.metal bc_astc_solid.metal [astc_fast.metal]");
    id<MTLDevice> dev=MTLCreateSystemDefaultDevice();require(dev!=nil,"no Metal GPU");id<MTLCommandQueue> q=[dev newCommandQueue];require(q!=nil,"no Metal queue");
    auto dp=pipeline(dev,argv[1],@"fusion_bc_decode");auto ap=pipeline(dev,argv[2],@"fusion_astc_solid");
    const simd_uint2 size={5,7};const size_t bytes=5*7*4;const NSUInteger shared=MTLResourceStorageModeShared;
    for(uint32_t bc3=0;bc3<2;bc3++){
        auto fmt=bc3?fusion::BC::bc3:fusion::BC::bc1;
        auto l=fusion::layout(5,7,fmt);std::vector<uint8_t> src(l.compressed);
        // Nontrivial deterministic data as well as cropped edges.
        for(size_t i=0;i<src.size();i++)src[i]=uint8_t(i*31+11);
        auto reference=fusion::decode(src,5,7,fmt);
        id<MTLBuffer> in=[dev newBufferWithBytes:src.data() length:src.size() options:shared];id<MTLBuffer> out=[dev newBufferWithLength:bytes options:shared];require(in&&out,"GPU buffers failed");
        submit(q,dp,5,7,^(id<MTLComputeCommandEncoder> e){[e setBuffer:in offset:0 atIndex:0];[e setBuffer:out offset:0 atIndex:1];[e setBytes:&size length:sizeof(size) atIndex:2];[e setBytes:&bc3 length:sizeof(bc3) atIndex:3];});
        require(std::memcmp(reference.data(),out.contents,bytes)==0,"GPU BC decode differs from CPU reference");
    }
    std::vector<uint8_t> rgba(bytes,123);auto reference=fusion::solid_astc(rgba,5,7);require(bool(reference),"CPU solid ASTC failed");
    id<MTLBuffer> in=[dev newBufferWithBytes:rgba.data() length:bytes options:shared];id<MTLBuffer> out=[dev newBufferWithLength:reference->size() options:shared];id<MTLBuffer> flags=[dev newBufferWithLength:4*sizeof(uint32_t) options:shared];require(in&&out&&flags,"ASTC buffers failed");
    auto run_astc=^{submit(q,ap,2,2,^(id<MTLComputeCommandEncoder> e){[e setBuffer:in offset:0 atIndex:0];[e setBuffer:out offset:0 atIndex:1];[e setBuffer:flags offset:0 atIndex:2];[e setBytes:&size length:sizeof(size) atIndex:3];});};
    std::memset(flags.contents,0,4*sizeof(uint32_t));run_astc();auto f=static_cast<uint32_t*>(flags.contents);for(int i=0;i<4;i++)require(f[i]==1,"valid ASTC block rejected");require(std::memcmp(reference->data(),out.contents,reference->size())==0,"GPU ASTC bytes differ from CPU reference");
    static_cast<uint8_t*>(in.contents)[4]=0;run_astc();require(f[0]==0,"mixed-color block accepted incorrectly");
    if(argc==4){
        auto fp=pipeline(dev,argv[3],@"fusion_astc_fast");
        for(size_t i=0;i<bytes;i++)rgba[i]=uint8_t(i*29+7);
        std::memcpy(in.contents,rgba.data(),bytes);
        submit(q,fp,2,2,^(id<MTLComputeCommandEncoder> e){[e setBuffer:in offset:0 atIndex:0];[e setBuffer:out offset:0 atIndex:1];[e setBuffer:flags offset:0 atIndex:2];[e setBytes:&size length:sizeof(size) atIndex:3];});
        for(unsigned by=0;by<2;by++)for(unsigned bx=0;bx<2;bx++){
            fusion::Block b{};for(unsigned j=0;j<4;j++)for(unsigned i=0;i<4;i++){
                auto offset=(std::min(6u,by*4+j)*5+std::min(4u,bx*4+i))*4;
                std::copy_n(rgba.data()+offset,4,b[j*4+i].begin());
            }
            auto ref=fusion::encode_fast(b);auto idx=by*2+bx;
            require(std::memcmp(ref.bytes.data(),static_cast<uint8_t*>(out.contents)+idx*16,16)==0,"GPU fast ASTC bytes differ");require(f[idx]==ref.max_error,"GPU error metric differs");
        }
        std::cout<<"Experimental fast ASTC CPU/GPU comparison passed\n";
        auto fused=pipeline(dev,argv[3],@"fusion_bc_astc_fast");
        for(uint32_t fmt=1;fmt<=3;fmt++){
            auto kind=fmt==1?fusion::BC::bc1:fmt==2?fusion::BC::bc2:fusion::BC::bc3;
            auto l=fusion::layout(5,7,kind);std::vector<uint8_t> bc(l.compressed);
            for(size_t i=0;i<bc.size();i++)bc[i]=uint8_t(i*31+11);
            auto expected=fusion::transcode_fast(bc,5,7,kind,255);
            id<MTLBuffer> packed=[dev newBufferWithBytes:bc.data() length:bc.size() options:shared];require(packed!=nil,"fused input allocation failed");
            submit(q,fused,2,2,^(id<MTLComputeCommandEncoder> e){[e setBuffer:packed offset:0 atIndex:0];[e setBuffer:out offset:0 atIndex:1];[e setBuffer:flags offset:0 atIndex:2];[e setBytes:&size length:sizeof(size) atIndex:3];[e setBytes:&fmt length:sizeof(fmt) atIndex:4];});
            require(std::memcmp(expected.bytes.data(),out.contents,expected.bytes.size())==0,"fused BC to ASTC bytes differ");
            require(*std::max_element(f,f+4)==expected.max_error,"fused error differs");
        }
        std::cout<<"Experimental fused BC1-BC3 to ASTC CPU/GPU comparison passed\n";

    }
    std::cout<<"Metal BC1/BC3 and solid ASTC fixtures passed (not game runtime)\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}}}
