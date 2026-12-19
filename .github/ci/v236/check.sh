#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
p=patches/0127-v23-4-6.patch
python3 "$ci/engine.py" "$llama" "$p"
git -C "$llama" apply --check "$PWD/$p"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.6 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.6 run=' "$llama/ggml/include/ps5lm-v13.h"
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
