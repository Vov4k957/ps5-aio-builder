#include "tablet-prefix.h"
#include <cassert>
#include <iostream>

int main(int argc, char **) {
    using namespace tablet_prefix;
    assert(enabled() == (argc == 2));
    assert(boundary(false, 600, 0, 900) == -1);
    assert(boundary(true, 0, 0, 900) == -1);
    assert(boundary(true, 600, 600, 900) == -1);
    assert(boundary(true, 600, 601, 900) == -1);
    assert(boundary(true, 600, 569, 900) == -1);
    assert(boundary(true, 600, 568, 900) == 600);
    assert(boundary(true, 600, 0, 600) == -1);
    assert(!reached(-1, -1));
    // Simulate arbitrary pre-existing batch breaks around the divergence.
    // The marker is checked AFTER appending, the snapshot BEFORE decoding.
    int trials = 0;
    for (int batch : {1, 7, 32, 127, 512, 2048}) {
        for (int shared = 0; shared <= 1061; ++shared) {
            for (int past : {0, shared / 2, shared}) {
                int mark = boundary(true, shared, past, 1061);
                int p = past, snapshots = 0;
                while (p < 1061) {
                    const int start = p;
                    do {
                        ++p;
                        if (reached(mark, p)) break;
                    } while (p < 1061 && p - start < batch && p % 137 != 0);
                    if (reached(mark, start)) {
                        assert(p > start && start == shared);
                        ++snapshots;
                    }
                }
                assert(snapshots == int(shared < 1061 && shared - past >= 32));
                ++trials;
            }
        }
    }
    std::cout << trials << " boundary cases passed\n";
}
