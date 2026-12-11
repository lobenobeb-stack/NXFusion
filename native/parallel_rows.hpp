#pragma once
#include <algorithm>
#include <atomic>
#include <cstddef>
#include <thread>
#include <vector>
namespace fusion {
// Work items must be independent, noexcept and write disjoint output rows.
// A worker limit of zero selects at most four workers. Small jobs stay serial.
template<class Fn> void parallel_rows(size_t rows,size_t blocks,unsigned limit,Fn fn){
    unsigned workers=limit?std::min(limit,8u):std::min(4u,std::max(1u,std::thread::hardware_concurrency()));
    workers=static_cast<unsigned>(std::min<size_t>(rows,workers));
    if(workers<2||blocks<4096){for(size_t y=0;y<rows;y++)fn(y);return;}
    std::atomic<size_t> next{0};
    auto run=[&]() noexcept {for(;;){size_t first=next.fetch_add(4,std::memory_order_relaxed);if(first>=rows)return;for(size_t y=first;y<std::min(rows,first+4);y++)fn(y);}};
    std::vector<std::thread> pool;
    // If starting a worker fails, existing workers and caller still finish all rows.
    try{pool.reserve(workers-1);for(unsigned i=1;i<workers;i++)pool.emplace_back(run);}catch(...){ }
    run();for(auto& t:pool)t.join();
}
}
