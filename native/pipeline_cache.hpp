#pragma once
#include <condition_variable>
#include <list>
#include <memory>
#include <mutex>
#include <utility>

namespace fusion {
// Device-specific values are retained by callers even after LRU eviction.
// In-progress entries count toward the limit and are never evicted mid-build.
template<class Key, class Value, size_t Capacity>
class PipelineCache {
    static_assert(Capacity > 0);
    struct Entry {
        explicit Entry(Key k) : key(std::move(k)) {}
        Key key;
        Value value{};
        bool ready = false;
        std::condition_variable finished;
    };
    std::mutex mutex;
    std::list<std::shared_ptr<Entry>> entries;

    void publish(const std::shared_ptr<Entry>& e, Value value) {
        {
            std::lock_guard<std::mutex> lock(mutex);
            e->value = std::move(value);
            e->ready = true;
            if (!e->value) entries.remove(e);
        }
        e->finished.notify_all();
    }

public:
    void clear() {
        // In-flight callers hold shared entries and will still be notified.
        // Destroy Metal objects after dropping the lock.
        decltype(entries) retired;
        std::lock_guard<std::mutex> lock(mutex);
        retired.swap(entries);
    }

    // A null result wakes all waiters and allows a subsequent call to retry.
    // Factories must not recursively request the same key.
    template<class Build> Value get(Key key, bool& hit, Build build) {
        hit = false;
        std::unique_lock<std::mutex> lock(mutex);
        for (auto it = entries.begin(); it != entries.end(); ++it) {
            auto e = *it;
            if (!(e->key == key)) continue;
            entries.splice(entries.begin(), entries, it);
            e->finished.wait(lock, [&] { return e->ready; });
            hit = bool(e->value);
            return e->value;
        }
        std::shared_ptr<Entry> evicted;
        if (entries.size() == Capacity) {
            for (auto it = entries.end(); it != entries.begin();) {
                if (!(*--it)->ready) continue;
                evicted = *it;
                entries.erase(it);
                break;
            }
            if (!evicted) {
                // No idle entry. Avoid blocking an unrelated pipeline.
                lock.unlock();
                return build();
            }
        }
        auto e = std::make_shared<Entry>(std::move(key));
        entries.push_front(e);
        lock.unlock();
        evicted.reset();
        try {
            Value created = build();
            publish(e, created);
            return created;
        } catch (...) {
            publish(e, {});
            throw;
        }
    }
};
}
