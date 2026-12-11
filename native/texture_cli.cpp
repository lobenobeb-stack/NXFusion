#include "texture_chain.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
static uint32_t dimension(const std::string& s){
    if(s.empty()||s.find_first_not_of("0123456789")!=std::string::npos)throw std::invalid_argument("invalid dimension");
    auto n=std::stoull(s);if(n>std::numeric_limits<uint32_t>::max())throw std::invalid_argument("dimension out of range");return static_cast<uint32_t>(n);
}
int main(int argc,char** argv){
    try{
        if(argc!=4&&argc!=6)throw std::invalid_argument("usage: fusion_texture bc1|bc2|bc3|bc4|bc5 width height [mip_count decoded_budget_bytes] (stdin compressed, stdout RGBA8)");
        auto f=fusion::bc_format(argv[1]);auto w=dimension(argv[2]),h=dimension(argv[3]);const uint32_t count=argc==6?dimension(argv[4]):1;const size_t budget=argc==6?dimension(argv[5]):64u*1024u*1024u;auto chain=fusion::plan_mips(w,h,f,count,budget);
#ifdef _WIN32
        // set binary mode before reading or writing raw bytes (see wrapper below).
        extern void fusion_binary_stdio();fusion_binary_stdio();
#endif
        std::vector<uint8_t> src(chain.source_bytes);std::cin.read(reinterpret_cast<char*>(src.data()),static_cast<std::streamsize>(src.size()));
        if(static_cast<size_t>(std::cin.gcount())!=src.size()||std::cin.peek()!=EOF)throw std::invalid_argument("compressed byte count mismatch");
        auto out=fusion::decode_mips(src,w,h,f,count,budget);std::cout.write(reinterpret_cast<const char*>(out.data()),static_cast<std::streamsize>(out.size()));if(!std::cout)throw std::runtime_error("output write failed");return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <cstdio>
void fusion_binary_stdio(){if(_setmode(_fileno(stdin),_O_BINARY)==-1||_setmode(_fileno(stdout),_O_BINARY)==-1)throw std::runtime_error("cannot enable binary stdio");}
#endif
