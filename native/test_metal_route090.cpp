#include "metal_route090.hpp"
#include <iostream>
int main() {
    unsigned count=0;
    for(unsigned bits=0;bits<32;++bits) {
        bool hw=bits&1,allow=bits&2,enabled=bits&4,srgb=bits&8,eligible=bits&16;
        bool native=fusion::metal_native_bc(hw,allow);
        bool astc=fusion::metal_try_astc(enabled,native,srgb,eligible);
        if(native!=(hw&&allow))return 1;
        if(astc!=(enabled&&!(hw&&allow)&&!srgb&&eligible))return 2;
        if(native&&astc)return 3;
        ++count;
    }
    std::cout<<count<<" texture route combinations passed\n";
}
