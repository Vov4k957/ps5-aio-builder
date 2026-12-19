#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
python3 "$ci/engine.py" "$llama" patches/0126-v23-3.patch
git -C "$llama" apply --check "$PWD/patches/0126-v23-3.patch"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.3 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.3 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'view233::store.read' "$llama/tools/server/server-context.cpp"
node "$ci/test.mjs"
source "$ci/../fast/parallel.sh"
check_prefix() {
    g++ -std=c++17 -O2 -pthread -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/view"
    "$tmp/view"
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v232/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json"
}
ps5lm_parallel check_prefix check_menu
echo "V23.3 checks passed"
