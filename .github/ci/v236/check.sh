#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
python3 "$ci/extract.py" "$llama" "$tmp"
source "$ci/../fast/parallel.sh"
check_apr() {
    g++ -std=c++17 -pthread -O1 -I"$llama/ggml/include" -I"$tmp" "$ci/test.cpp" -o "$tmp/test"
    for m in expert projection pair adaptive early gap16 dense off legacy; do
        PS5LM_APR236="$m" "$tmp/test" "$tmp/history"
    done
    for m in base tail32 tail128 phase equal miss cost second protect profile; do
        PS5LM_CACHE236="$m" "$tmp/test" "$tmp/history"
    done
    PS5LM_APR236=early PS5LM_ROWS236=two PS5LM_CACHE236=phase "$tmp/test" "$tmp/history"
    python3 "$ci/replay.py" --test
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json"
}
ps5lm_parallel check_apr check_menu
echo "V23.4-6: native APR mock, cache ownership, replay and menu migration passed"
