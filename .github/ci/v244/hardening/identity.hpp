// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <string>

namespace weights244 {
// Fast-mode freshness check for a read-only PKG. Not a substitute for a
// complete hash. Include both ends and interior pages even on coarse clocks.
inline bool pages(const std::string &path, uint64_t bytes, std::string &out) {
    constexpr uint64_t page = 4096, count = 64;
    static_assert(sizeof(long)>=8, "64-bit offsets required");
    if (!bytes || bytes > INT64_MAX) return false;
    const uint64_t n = std::min(bytes, count*page);
    out.resize(size_t(n));
    auto *f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    bool ok = true;
    if (n == bytes) {
        ok = std::fread(out.data(), 1, n, f) == n;
    } else {
        const uint64_t step = (bytes-page)/(count-1);
        for (uint64_t i=0; i<count; ++i) {
            const uint64_t pos = i==count-1 ? bytes-page : step*i;
            if (std::fseek(f, long(pos), SEEK_SET) ||
                std::fread(out.data()+i*page, 1, page, f) != page) {
                ok = false;
                break;
            }
        }
    }
    ok = ok && std::fgetc(f)==EOF && !std::ferror(f);
    return std::fclose(f)==0 && ok;
}
}
