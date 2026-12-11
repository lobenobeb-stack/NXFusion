#include "adaptive_texture.hpp"
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <cstdio>
#endif
static uint32_t number(const char* p){std::string s(p);if(s.empty()||s.find_first_not_of("0123456789")!=std::string::npos)throw std::invalid_argument("expected unsigned integer");auto n=std::stoull(s);if(n>UINT32_MAX)throw std::invalid_argument("integer overflow");return uint32_t(n);}
int main(int argc,char** argv){try{
    if(argc!=7)throw std::invalid_argument("usage: fusion_adaptive bc1|bc2|bc3 width height mip_count output_budget max_error (stdin BC, stdout raw output; stderr JSON layout)");
    auto f=fusion::bc_format(argv[1]);auto w=number(argv[2]),h=number(argv[3]),count=number(argv[4]),budget=number(argv[5]),limit=number(argv[6]);
    auto chain=fusion::plan_mips(w,h,f,count,std::numeric_limits<size_t>::max());
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1||_setmode(_fileno(stdout),_O_BINARY)==-1)throw std::runtime_error("binary stdio failed");
#endif
    std::vector<uint8_t> src(chain.source_bytes);std::cin.read(reinterpret_cast<char*>(src.data()),static_cast<std::streamsize>(src.size()));if(static_cast<size_t>(std::cin.gcount())!=src.size()||std::cin.peek()!=EOF)throw std::invalid_argument("compressed byte count mismatch");
    auto r=fusion::adaptive_texture(src,w,h,f,count,budget,limit);
    std::cout.write(reinterpret_cast<const char*>(r.bytes.data()),static_cast<std::streamsize>(r.bytes.size()));if(!std::cout)throw std::runtime_error("output write failed");
    std::cerr<<"{\"format\":\""<<(r.storage==fusion::TextureStorage::astc4x4?"astc4x4":"rgba8")<<"\",\"estimated_max_error\":"<<r.estimated_error<<",\"bytes\":"<<r.bytes.size()<<",\"levels\":[";
    for(size_t i=0;i<r.levels.size();i++){auto l=r.levels[i];if(i)std::cerr<<',';std::cerr<<"{\"width\":"<<l.width<<",\"height\":"<<l.height<<",\"offset\":"<<l.offset<<",\"bytes\":"<<l.bytes<<'}';}std::cerr<<"]}\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}}
