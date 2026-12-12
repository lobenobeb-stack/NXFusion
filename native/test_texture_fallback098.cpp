#include "metal_fallback098.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
using fusion::TextureRoute098;
static void require(bool x) { if (!x) throw std::runtime_error("unexpected texture fallback"); }
int main() {
    unsigned n=0;
    for(unsigned bits=0;bits<32;++bits) {
        bool native=bits&1, gpu=bits&2, native_ok=bits&4, gpu_ok=bits&8, cpu_ok=bits&16;
        std::string calls;
        const auto result=fusion::texture_fallback098(native,gpu,
            [&]{calls+='N';return native_ok;},[&]{calls+='G';return gpu_ok;},[&]{calls+='C';return cpu_ok;});
        std::string expected;
        if(native) expected+='N';
        if(native&&native_ok) require(result==TextureRoute098::native_bc);
        else {
            if(gpu) expected+='G';
            if(gpu&&gpu_ok) require(result==TextureRoute098::gpu_astc);
            else {expected+='C';require(result==(cpu_ok?TextureRoute098::cpu:TextureRoute098::none));}
        }
        require(calls==expected);++n;
    }
    std::cout<<n<<" route success/failure combinations passed\n";
}
