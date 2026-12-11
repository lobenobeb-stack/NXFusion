#include "runtime_texture.h"
#include <algorithm>
#include <chrono>
#include <iostream>
#include <random>
#include <vector>
int main(){const uint32_t w=2048,h=2048;const size_t pitch=w/4*16;std::vector<uint8_t> src(pitch*h/4);std::mt19937 r(65);for(auto& v:src)v=static_cast<uint8_t>(r());fx_input_level level{w,h,0,pitch};fx_policy p{32*1024*1024,0,0,0,0,0};std::vector<double> times[2];for(int i=0;i<12;i++)for(int n=0;n<2;n++){int k=(n+i)%2;auto start=std::chrono::steady_clock::now();fx_texture* out=nullptr;if(fx_texture_prepare_workers(src.data(),src.size(),FX_BC3,&level,1,&p,k?4:1,&out,nullptr,0)!=FX_OK)return 1;auto end=std::chrono::steady_clock::now();fx_texture_free(out);if(i>=2)times[k].push_back(std::chrono::duration<double,std::milli>(end-start).count());}for(int i=0;i<2;i++){std::sort(times[i].begin(),times[i].end());std::cout<<(i?4:1)<<" worker(s): median "<<(times[i][4]+times[i][5])/2<<" ms\n";}}
