#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
p=patches/0128-v23-7-10.patch
cp "$ci/0128-v23-7-10.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.10 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.10 run=' "$llama/ggml/include/ps5lm-v13.h"
source "$ci/../fast/parallel.sh"
check_policy() {
    g++ -std=c++17 -pthread -O1 -I"$llama/ggml/include" "$ci/test.cpp" -o "$tmp/test"
    "$tmp/test"
    python3 "$ci/swift.py" --test
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json" "$ci/../v236/menu-defaults.json"
}
ps5lm_parallel check_policy check_menu
echo "V23.7-10: host policy, rollback references, Swift sizing and menu migration passed"
