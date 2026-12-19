// SPDX-License-Identifier: MIT
// Text-only recurrent checkpoints for b13494. Inspired by flyingdoog/tandem.
#pragma once
#include <cstdlib>
#include <cstring>

namespace tablet_prefix {
inline bool enabled() {
    static const bool on = [] {
        const char * s = std::getenv("TABLET_PREFIX");
        return s && std::strcmp(s, "1") == 0;
    }();
    return on;
}

// Mark one boundary only. The b13494 slot scheduler owns all restore decisions.
// We never change tokens, positions, state or the number of cached tokens here.
inline int boundary(bool eligible, int shared, int restored, int total) {
    return eligible && restored >= 0 && shared >= restored && shared < total &&
           shared - restored >= 32 ? shared : -1;
}

inline bool reached(int mark, long long position) {
    return mark > 0 && mark == position;
}
}
