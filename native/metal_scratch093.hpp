#pragma once
#include <algorithm>
#include <cstddef>
#include <limits>
#include <stdexcept>
namespace fusion {
struct MetalScratch093 {
    std::size_t input=0, output=0, errors=0;
    void include(std::size_t a,std::size_t b,std::size_t c) {
        if(!a||!b||!c) throw std::invalid_argument("zero scratch size");
        input=std::max(input,a); output=std::max(output,b); errors=std::max(errors,c);
    }
    std::size_t checked_total(std::size_t budget,std::size_t max_buffer) const {
        if(!input||!output||!errors)throw std::invalid_argument("empty scratch plan");
        if(input>max_buffer||output>max_buffer||errors>max_buffer||
           input>budget||output>budget-input||errors>budget-input-output)
            throw std::length_error("reusable Metal scratch exceeds budget");
        return input+output+errors;
    }
};
}
