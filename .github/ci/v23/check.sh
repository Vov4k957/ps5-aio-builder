#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
cd "$tmp"
# Keep the exact shipping header, with telemetry redirected only in the host copy.
cp "$llama"/ggml/include/ps5lm-v{13,15,22,23}.h .
sed -i 's@/data/PS5LM/@@g' ps5lm-v22.h
source "$ci/../fast/parallel.sh"
check_requests() {
    for opts in -DCONTROL22 -DTEST23; do
        g++ -std=c++17 -O1 -pthread -I. "$opts" "$ci/request.cpp" -o request
        PS5LM_QUANT=stats ./request quant-v22.tsv
    done
    python3 "$ci/analyze.py" selftest quant-v22.tsv
}
check_pool() {
    g++ -std=c++17 -O2 -pthread "$ci/pool.cpp" -o pool
    ./pool
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o menu
    ./menu "$ci/menu-defaults.json"
}
ps5lm_parallel check_requests check_pool check_menu
python3 "$ci/quality.py" selftest
echo "V23.1 regression checks passed"
