#include "astc_fast.hpp"
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <cstdio>
#endif
static uint32_t number(const char* p){std::string s(p);if(s.empty()||s.find_first_not_of("0123456789")!=std::string::npos)throw std::invalid_argument("expected unsigned integer");auto n=std::stoull(s);if(n>UINT32_MAX)throw std::invalid_argument("integer overflow");return uint32_t(n);}
int main(int argc,char** argv){try{
    if(argc!=5)throw std::invalid_argument("usage: fusion_astc bc1|bc2|bc3 width height max_error (stdin BC, stdout ASTC file)");
    const auto fmt=fusion::bc_format(argv[1]);const auto w=number(argv[2]),h=number(argv[3]),limit=number(argv[4]);const auto l=fusion::layout(w,h,fmt);
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1||_setmode(_fileno(stdout),_O_BINARY)==-1)throw std::runtime_error("binary stdio failed");
#endif
    std::vector<uint8_t> src(l.compressed);std::cin.read(reinterpret_cast<char*>(src.data()),static_cast<std::streamsize>(src.size()));if(static_cast<size_t>(std::cin.gcount())!=src.size()||std::cin.peek()!=EOF)throw std::invalid_argument("compressed byte count mismatch");
    const auto r=fusion::transcode_fast(src,w,h,fmt,limit);std::array<uint8_t,16> hdr{0x13,0xab,0xa1,0x5c,4,4,1};for(unsigned i=0;i<3;i++){hdr[7+i]=uint8_t(w>>(8*i));hdr[10+i]=uint8_t(h>>(8*i));}hdr[13]=1;
    std::cout.write(reinterpret_cast<const char*>(hdr.data()),16);std::cout.write(reinterpret_cast<const char*>(r.bytes.data()),static_cast<std::streamsize>(r.bytes.size()));if(!std::cout)throw std::runtime_error("output write failed");std::cerr<<"max linear channel error: "<<r.max_error<<'\n';return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}}
