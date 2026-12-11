#include "adaptive_texture.hpp"
#include <cassert>
#include <iostream>
int main(){using namespace fusion;
    auto chain=plan_mips(5,7,BC::bc1,3,1024);std::vector<uint8_t> solid(chain.source_bytes);
    for(size_t i=0;i<solid.size();i+=8)solid[i+1]=248;
    auto a=adaptive_texture(solid,5,7,BC::bc1,3,96,0);
    assert(a.storage==TextureStorage::astc4x4&&a.bytes.size()==96&&a.levels[1].offset==64&&a.levels[2].offset==80);
    for(size_t i=0;i<a.bytes.size();i+=16)assert(a.bytes[i]==66);
    std::vector<uint8_t> one(solid.begin(),solid.begin()+8);
    auto b=adaptive_texture(one,1,1,BC::bc1,1,4,0);
    assert(b.storage==TextureStorage::rgba8&&b.bytes==std::vector<uint8_t>({255,0,0,255}));
    auto bc2=plan_mips(8,8,BC::bc2,2,1024);std::vector<uint8_t> mixed(bc2.source_bytes);
    for(size_t i=0;i<mixed.size();i+=16){mixed[i+8]=0;mixed[i+9]=248;}
    const uint8_t complex[]={0xf0,0xf0,0x0f,0x0f,0xf0,0xf0,0x0f,0x0f,0,0xf8,0xe0,7,0xe4,0xe4,0xe4,0xe4};
    std::copy_n(complex,16,mixed.data()+64); // reject at final mip
    auto c=adaptive_texture(mixed,8,8,BC::bc2,2,320,0);
    assert(c.storage==TextureStorage::rgba8&&c.bytes==decode_mips(mixed,8,8,BC::bc2,2,320));
    assert(c.levels[1].offset==256&&c.bytes.size()==320);
    bool fail=false;try{adaptive_texture(mixed,8,8,BC::bc2,2,80,0);}catch(const std::length_error&){fail=true;}assert(fail);
    fail=false;try{adaptive_texture({},8,8,BC::bc2,2,320,0);}catch(const std::invalid_argument&){fail=true;}assert(fail);
    std::cout<<"whole-chain fallback, late mip rejection, tight budget and edge tests passed\n";
    return 0;
}
