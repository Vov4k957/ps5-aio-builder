// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <utility>
#include <vector>

// The loader owns one cache for this table. No static tensor pointer can
// survive destruction of the model, even if a later load reuses its address.
namespace ple244 {
constexpr size_t slots = 1u << 18;
constexpr size_t ways = 4;
constexpr size_t page = 4096;
constexpr size_t swift_rows = 160003584;
constexpr size_t swift_width = 72;
using Miss = std::pair<size_t, int32_t>;

inline uint32_t mix(uint32_t x) {
    // Fold high head/offset bits into the set index. Keys are always checked in full.
    x ^= x >> 16;
    x *= 2654435761u;
    return x ^ (x >> 16);
}

struct Counts {
    unsigned long long batches=0, rows=0, hits=0, dedup=0, loads=0, evictions=0;
    unsigned long long reread=0, untracked=0, pages=0, revisit=0, crossing=0;
    unsigned long long paired=0, work_us=0, finish_us=0, sample_us=0;
};

// Only for sample. One history per request across phases. Displaced row IDs
// are retained as tags, never as data. A full probe window can undercount
// rereads, never introduce a false positive. Report such omissions explicitly.
struct History {
    uint64_t epoch = 0;
    std::vector<int32_t> evicted;
    std::vector<uint64_t> seen;
    std::vector<uint32_t> batch;
    void start(uint64_t current) {
        if (epoch == current && !evicted.empty() && !seen.empty()) return;
        evicted.assign(slots, -1);
        // File-relative page numbers are rebased at the page containing byte 0
        // of the tensor. Allow an unaligned first byte and a partial last page.
        constexpr size_t n = (swift_rows * swift_width + 2*(page-1)) / page;
        seen.assign((n+63)/64, 0);
        epoch = current;
    }
    bool tag(int32_t key, bool insert, Counts & c) {
        const size_t first = mix(uint32_t(key));
        for (size_t j=0; j<16; ++j) {
            int32_t & t = evicted[(first+j) & (slots-1)];
            if (t == key) return true;
            if (t < 0) {
                if (insert) t = key;
                return false;
            }
        }
        if (insert) ++c.untracked;
        return false;
    }
    // Called after a successful read and before publishing ANY of its misses.
    // Count each requested page once per gather, even for straddling rows.
    void observe(const std::vector<Miss> & misses, uint64_t offset, Counts & c) {
        batch.clear();
        for (const auto & m : misses) {
            c.reread += tag(m.second, false, c);
            const size_t pos = size_t(offset % page) + size_t(m.second)*swift_width;
            const size_t last = (pos+swift_width-1)/page;
            batch.push_back(uint32_t(pos/page));
            if (last != pos/page) {
                ++c.crossing;
                batch.push_back(uint32_t(last));
            }
        }
        std::sort(batch.begin(), batch.end());
        const auto end = std::unique(batch.begin(), batch.end());
        for (auto it=batch.begin(); it!=end; ++it) {
            const uint64_t bit = uint64_t(1) << (*it & 63);
            uint64_t & word = seen[*it >> 6];
            ++c.pages;
            c.revisit += (word & bit) != 0;
            word |= bit;
        }
    }
};

enum class Policy { direct, two, keep };

struct Cache {
    std::mutex lock;
    const void * tensor = nullptr;
    size_t width = 0;
    uint64_t offset = 0;
    uint16_t file = 0;
    Policy policy = Policy::direct;
    std::vector<int32_t> keys;
    std::vector<uint8_t> data;
    // One byte per set: low four bits are second chances, bits 4..5 the clock hand.
    std::vector<uint8_t> state;
    History history;

    void ensure(const void * owner, size_t bytes, uint16_t part, uint64_t start, Policy choice) {
        if (tensor==owner && width==bytes && file==part && offset==start && policy==choice) return;
        tensor = nullptr;
        history = {};
        keys.assign(slots, -1);
        data.resize(slots*bytes);
        state.assign(choice==Policy::keep ? slots/ways : 0, 0);
        width=bytes; file=part; offset=start; policy=choice;
        tensor=owner;
    }

    // With keep, probe all four tags before choosing a victim. An empty
    // slot is always preferable. Only reuse, never insertion, earns a chance.
    size_t locate(int32_t key, bool publish) {
        if (policy!=Policy::keep) {
            const size_t main = (uint64_t(uint32_t(key))*2654435761ULL) & (slots-1);
            if (policy==Policy::two) {
                const size_t alt = main ^ (slots/2);
                if (keys[alt]==key || (keys[main]>=0 && keys[main]!=key && keys[alt]<0)) return alt;
            }
            return main;
        }
        const size_t set = mix(uint32_t(key)) & (slots/ways-1);
        const size_t base = ways*set;
        auto & flags = state[set];
        size_t empty = ways;
        for (size_t j=0; j<ways; ++j) {
            if (keys[base+j]==key) {
                if (!publish) flags |= uint8_t(1u << j);
                return base+j;
            }
            if (keys[base+j]<0 && empty==ways) empty=j;
        }
        if (empty!=ways) return base+empty;
        size_t j = flags >> 4;
        if (!publish) return base+j; // Miss probe cannot age or evict anything.
        for (size_t n=0; n<ways && (flags & (1u<<j)); ++n) {
            flags &= uint8_t(~(1u<<j));
            j=(j+1)%ways;
        }
        flags=uint8_t((flags & 15u) | (((j+1)%ways)<<4));
        return base+j;
    }
};
} // namespace ple244
