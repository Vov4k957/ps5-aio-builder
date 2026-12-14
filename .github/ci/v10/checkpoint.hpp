// N is a count: removing [N, end) at a compact pool boundary only needs
// complete pooled keys. Raw keys for incomplete groups expire in the ring.
#include <algorithm>
#include <cstdint>

namespace ps5lm_v10 {
struct Pins { int64_t first, tail; };

inline Pins schedule(int64_t total, int64_t cached, int64_t batch, int64_t gap,
                     int64_t stride, int64_t origin) {
    if (total <= 1 || cached >= total) return {0, 0};
    stride = std::max<int64_t>(1, stride);
    origin = std::max<int64_t>(0, origin);
    const auto floor_pool = [&](int64_t n) -> int64_t {
        return n > origin ? origin + (n - origin) / stride * stride : origin;
    };
    // Keep a small suffix for logits and minor prompt edits. Never rewind
    // already accepted tokens just to manufacture a checkpoint.
    int64_t tail = floor_pool(total - std::min<int64_t>(4, batch));
    if (tail < cached || tail <= origin) tail = floor_pool(total - 1);
    if (tail < cached || tail <= origin || tail >= total) return {0, 0};
    int64_t first = 0;
    if (cached > origin) {
        first = floor_pool(cached + stride - 1);
        if (first > tail) first = 0;
    } else {
        const int64_t mid = floor_pool(total / 2);
        if (mid > origin && mid - origin >= gap && tail - mid >= gap) first = mid;
    }
    return {first, tail};
}
} // namespace ps5lm_v10
