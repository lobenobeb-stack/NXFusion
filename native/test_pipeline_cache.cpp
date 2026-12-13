#include "pipeline_cache.hpp"
#include <atomic>
#include <cassert>
#include <future>
#include <stdexcept>
#include <vector>
using Cache = fusion::PipelineCache<int, std::shared_ptr<int>, 2>;

int main() {
    Cache cache;
    std::atomic<int> calls{0}, hits{0};
    std::promise<void> entered, release;
    auto gate = release.get_future().share();
    auto get = [&] {
        bool hit;
        auto result = cache.get(17, hit, [&] {
            if (++calls == 1) entered.set_value();
            gate.wait();
            return std::make_shared<int>(101);
        });
        if (hit) ++hits;
        return result;
    };
    std::vector<std::future<std::shared_ptr<int>>> jobs;
    for (int i=0;i<12;++i) jobs.push_back(std::async(std::launch::async, get));
    entered.get_future().wait();
    // Building a different shader must not wait on the blocked first factory.
    bool hit;
    auto fill = [] { return std::make_shared<int>(42); };
    auto other = cache.get(18,hit,fill);
    assert(!hit && *other == 42);
    release.set_value();
    auto first = jobs.front().get();
    for (size_t i=1;i<jobs.size();++i) assert(jobs[i].get() == first);
    assert(calls == 1 && hits == 11 && *first == 101);
    assert(cache.get(17,hit,fill)==first && hit);
    assert(cache.get(19,hit,fill) && !hit);
    assert(cache.get(18,hit,fill)!=other && !hit && *other==42);
    assert(!cache.get(22,hit,[]{return std::shared_ptr<int>{};}) && !hit);
    try {
        cache.get(22,hit,[]()->std::shared_ptr<int>{throw std::runtime_error("compile failed");});
        assert(false);
    } catch(const std::runtime_error&) {}
    assert(cache.get(22,hit,fill) && !hit);
    assert(cache.get(22,hit,fill) && hit);
    cache.clear();
    assert(cache.get(22,hit,fill) && !hit);
}
