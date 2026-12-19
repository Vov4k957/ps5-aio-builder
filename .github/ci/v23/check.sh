#!/usr/bin/env bash
# Run from the pinned PS5LM tree, after v22 regression checks.
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama=$PWD/third_party/llama.cpp
app=$PWD/ps5/app
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
export PYTHONDONTWRITEBYTECODE=1
python3 "$ci/engine.py" "$llama" patches/0124-v23-1.patch
git -C "$llama" apply --check "$PWD/patches/0124-v23-1.patch"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.1 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'ps5lm23::end(task->id,aborted13 || perf15.cancelled' "$llama/tools/server/server-context.cpp"
grep -Fq 'PS5V23.1 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'mem23.fraction()' "$app/dashboard.cpp"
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
