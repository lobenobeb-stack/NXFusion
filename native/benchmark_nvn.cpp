// Compile this harness twice with the same flags, changing only nvn_deswizzle.c.
#include "nvn_stream.hpp"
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
    if (argc == 2 && std::string(argv[1]) == "--bc3-decoder") {
#if defined(__x86_64__) || defined(_M_X64)
        if (fusion::bc3_has_ssse3()) { std::cout << "ssse3\n"; return 0; }
#endif
        std::cout << "scalar\n";
        return 0;
    }
    const auto begin = Clock::now();
    const bool streaming = argc == 7 && std::string(argv[6]) == "stream";
    if (argc != 6 && !streaming) return 2;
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
    std::vector<uint8_t> tiled(3 * storage.size), blocks(streaming ? 0 : layout.compressed), image(layout.rgba);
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
    // Use the pinned descriptor calculator as the fixture generator only.
    // A streamed frame traverses tiled memory directly and never allocates blocks.
    unsigned th = 0, td = 0;
    nvn_tex_level_tiles(&d, 0, &th, &td);
    if (th > 5 || td) return 3;
    const fusion::TiledMip mip{w, h, 0, nvn_tex_level_gobs(&d, 0), 1u << th};
    const auto gob = order ? fusion::GobOrder::nvn2 : fusion::GobOrder::nvn;
    size_t scratch = 0;
    auto stream = [&](unsigned index, bool compressed) {
        const fusion::NVNStream plan(storage.size, gob, FX_BC3, &mip, 1, compressed,
                                    layout.rgba + layout.compressed, 1024*1024);
        if (!compressed) scratch = plan.scratch_bytes();
        plan.upload(tiled.data()+index*storage.size, storage.size,
            [&](size_t, size_t y, size_t, size_t height, const uint8_t* data, size_t pitch) {
                if (compressed) std::memcpy(blocks.data()+y/4*pitch, data, pitch*((height+3)/4));
                else std::memcpy(image.data()+y*pitch, data, pitch*height);
            });
    };
    auto render = [&](unsigned index) {
        if (streaming) stream(index, false);
        else { draw(index); raster(); }
    };
    render(0);
    const auto startup = ns(begin);
    std::vector<long long> untile, frame;
    untile.reserve(frames); frame.reserve(frames);
    for(unsigned i=0;i<3;++i) render(i);
    for(unsigned i=0;i<frames;++i) {
        auto start = Clock::now(); render(i%3); frame.push_back(ns(start));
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
    // Collect the separate compressed-only timings after capturing the RSS
    // for synthetic RGBA frames, before writing both outputs for comparison.
    blocks.resize(layout.compressed);
    auto copy = [&](unsigned index) {
        if (streaming) stream(index, true);
        else draw(index);
    };
    for(unsigned i=0;i<3;++i) copy(i);
    for(unsigned i=0;i<frames;++i) {
        auto start = Clock::now(); copy(i%3); untile.push_back(ns(start));
    }
    std::ofstream output(argv[5],std::ios::binary);
    for(unsigned i=0;i<3;++i){
        copy(i); render(i);
        for(const auto* bytes:{&blocks,&image})
            output.write(reinterpret_cast<const char*>(bytes->data()),bytes->size());
    }
    output.close();
    if (!output) return 5;
    std::cout << startup << ' ' << peak << ' ' << (streaming ? scratch : layout.compressed) << '\n';
    for(unsigned i=0;i<frames;++i) std::cout << untile[i] << ' ' << frame[i] << '\n';
}
