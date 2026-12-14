#include "checkpoint.hpp"
#include <cassert>
#include <cstdio>

int main() {
    using namespace ps5lm_v10;
    // Console trace: prompt 17411, 32768 generated, final indexed position 50177.
    for (int k : {2, 4, 8, 16, 32, 64, 128}) {
        auto accepts = [=](int64_t p) {
            return p % k == 0 || 50177 - p < 4096 - k;
        };
        assert(!accepts(8705) && !accepts(17407));
        const auto p = schedule(17411, 0, 2048, 2048, k, 0);
        assert(p.first == 8704 && p.tail == 17407 / k * k);
        assert(accepts(p.first) && accepts(p.tail));
        assert(schedule(17411, p.tail, 2048, 2048, k, 0).tail == p.tail);
        for (auto off : {0, 3}) {
            for (int64_t n : {5, 65, 4097, 17411, 50178, 98304, 131072}) {
                for (int64_t cache : {int64_t(0), n/2, n-5, n-1}) {
                    auto a = schedule(n, cache, 1024, 2048, k, off);
                    for (int64_t q : {a.first, a.tail}) {
                        if (q) assert(q > off && (q-off)%k == 0 && q >= cache && q < n);
                    }
                    assert(a.first <= a.tail);
                }
            }
        }
    }
    assert(schedule(17411, 0, 2048, 2048, 1, 0).tail == 17407);
    assert(schedule(17411, 16498, 2048, 2048, 8, 0).first == 16504);
    assert(schedule(17411, 17409, 2048, 2048, 8, 0).tail == 0);
    puts("Long rewind and resume boundaries passed");
}
