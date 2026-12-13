// Compile this harness twice with the same flags, changing only nvn_deswizzle.c.
#include "texture.hpp"
extern "C" {
#include <nvn_deswizzle.h>
}
#include <chrono>
#include <fstream>
#include <iostream>
#include <random>
#include <sys/resource.h>
using Clock = std::chrono::steady_clock;
static long long ns(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
}

int main(int argc, char** argv) {
    const auto begin = Clock::now();
    if (argc != 6) return 2;
    const unsigned order = std::stoul(argv[1]), frames = std::stoul(argv[2]);
    const unsigned w = std::stoul(argv[3]), h = std::stoul(argv[4]);
    if (order > 1 || frames < 6 || frames > 2000 || !w || !h || w > 4096 || h > 4096) return 2;
    nvn_texdesc d{};
    d.width=w; d.height=h; d.levels=1; d.depth=1; d.target=1; d.format=0x44; // BC3
    d.gob_order = uint16_t(order);
    nvn_texlayout storage{};
    nvn_tex_layout(&d, &storage);
    if (storage.bpb != 16 || !storage.size || storage.size > 64u*1024*1024) return 3;
    const auto layout = fusion::layout(w,h,fusion::BC::bc3);
    std::vector<uint8_t> tiled(3 * storage.size), blocks(layout.compressed), image(layout.rgba);
    std::mt19937 rng(0x145297);
    for (auto& v : tiled) v = uint8_t(rng());
    auto draw = [&](unsigned index) {
        const auto* src = tiled.data() + index * storage.size;
        if (nvn_deswizzle(&d,0,0,src,blocks.data(),layout.bw*16)) throw std::runtime_error("deswizzle");
    };
    // Same software BC3 rasterizer for both variants, including odd edge sizes.
    auto raster = [&]() {
        for (size_t by=0;by<layout.bh;++by) for (size_t bx=0;bx<layout.bw;++bx) {
            auto pixels=fusion::decode_block(blocks.data()+(by*layout.bw+bx)*16, fusion::BC::bc3);
            for(size_t y=0;y<4 && by*4+y<h;++y) for(size_t x=0;x<4 && bx*4+x<w;++x)
                std::copy_n(pixels[4*y+x].begin(),4,image.data()+((by*4+y)*w+bx*4+x)*4);
        }
    };
    draw(0); raster();
    const auto startup = ns(begin);
    std::vector<long long> untile, frame;
    untile.reserve(frames); frame.reserve(frames);
    for(unsigned i=0;i<3;++i){draw(i);raster();}
    // Separate the CPU copy from the end-to-end synthetic frame. Avoid measuring
    // the extra timer or output serialization in the raster workload.
    for(unsigned i=0;i<frames;++i) {
        auto start = Clock::now(); draw(i%3); untile.push_back(ns(start));
    }
    for(unsigned i=0;i<frames;++i) {
        auto start = Clock::now(); draw(i%3); raster(); frame.push_back(ns(start));
    }
    // Linux getrusage can retain the launcher's pre-exec high water mark.
#ifdef __linux__
    std::ifstream status("/proc/self/status");
    std::string label;
    uint64_t peak = 0;
    while (status >> label) {
        if (label == "VmHWM:") { status >> peak; break; }
        std::getline(status, label);
    }
    if (!peak) return 4;
    peak *= 1024;
#elif defined(__APPLE__)
    struct rusage usage{};
    if (getrusage(RUSAGE_SELF,&usage)) return 4;
    uint64_t peak = usage.ru_maxrss;
#else
#error "The CPU benchmark needs Linux or macOS RSS accounting"
#endif
    std::ofstream output(argv[5],std::ios::binary);
    for(unsigned i=0;i<3;++i){
        draw(i); raster();
        for(const auto* bytes:{&blocks,&image})
            output.write(reinterpret_cast<const char*>(bytes->data()),bytes->size());
    }
    output.close();
    if (!output) return 5;
    std::cout << startup << ' ' << peak << '\n';
    for(unsigned i=0;i<frames;++i) std::cout << untile[i] << ' ' << frame[i] << '\n';
}
