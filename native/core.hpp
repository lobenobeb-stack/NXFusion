#pragma once
#include <cstdint>
#include <optional>
#include <map>
#include <stdexcept>

namespace fusion {
// Virtual offsets only: no OS allocation or guest mappings are performed.
class RegionPlanner {
    uint64_t capacity;
    std::map<uint64_t, uint64_t> regions;
public:
    explicit RegionPlanner(uint64_t bytes) : capacity(bytes) {}
    std::optional<uint64_t> reserve(uint64_t size, uint64_t align) {
        if (!size || !align || (align & (align - 1))) return {};
        uint64_t cursor = 0;
        auto fit = [&](uint64_t limit) -> std::optional<uint64_t> {
            uint64_t pad = (align - (cursor % align)) % align;
            if (cursor > limit || pad > limit - cursor) return {};
            uint64_t start = cursor + pad;
            if (size > limit - start) return {};
            return start;
        };
        std::optional<uint64_t> found;
        for (auto [start, length] : regions) {
            found = fit(start);
            if (found) break;
            cursor = start + length;
        }
        if (!found) found = fit(capacity);
        if (found) regions.emplace(*found, size);
        return found;
    }
    // Largest aligned contiguous hole; does not reserve or shrink guest regions.
    uint64_t largest_free(uint64_t align) const {
        if (!align || (align & (align-1))) throw std::invalid_argument("alignment must be a power of two");
        uint64_t cursor=0,best=0;
        auto inspect=[&](uint64_t end) {
            const uint64_t pad=(align-cursor%align)%align;
            if(cursor<=end && pad<=end-cursor && end-cursor-pad>best) best=end-cursor-pad;
        };
        for(auto [start,length]:regions){inspect(start);cursor=start+length;}
        inspect(capacity);return best;
    }
    bool release(uint64_t offset) { return regions.erase(offset) == 1; }
};
// A selection policy, not a texture encoder. Unsupported routes remain blocked.
enum class TexturePath { native_bc, astc_transcode, decoded_pixels, unsupported };
inline TexturePath texture_path(bool native_bc, bool astc_sample, bool validated_transcoder,
                                bool validated_decoder, bool decoded_format_supported) {
    if (native_bc) return TexturePath::native_bc;
    if (astc_sample && validated_transcoder) return TexturePath::astc_transcode;
    if (validated_decoder && decoded_format_supported) return TexturePath::decoded_pixels;
    return TexturePath::unsupported;
}
}
