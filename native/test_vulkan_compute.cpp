#include "vulkan_compute.hpp"
#include "fusion_test_spirv.hpp"
#include <iostream>

int main() {
    fusion::VulkanCompute compute(fusion_test_spirv);
    for (unsigned n : {0,1,63,64,65,8193}) {
        std::vector<float> values(n);
        for(unsigned i=0;i<n;++i) values[i]=float(i)-42;
        auto result=compute.run(values);
        if (result.size()!=n) return 1;
        for(unsigned i=0;i<n;++i)
            if (result[i]!=values[i]*2+1) return 2;
    }
    std::cout<<"Vulkan compute and synchronized readback passed\n";
}
