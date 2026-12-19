#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
p=patches/0129-v23final.patch
cp "$ci/0129-v23final.patch" "$p"
glslc -fshader-stage=compute --target-env=vulkan1.1 "$ci/rows.comp" -o "$tmp/rows.spv"
spirv-val --target-env vulkan1.1 "$tmp/rows.spv"
python3 "$ci/embed.py" "$tmp/rows.spv" >> "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.final grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.final run=' "$llama/ggml/include/ps5lm-v13.h"
source "$ci/../fast/parallel.sh"
check_model() {
    g++ -std=c++17 -O1 -pthread -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/model"
    "$tmp/model" "$tmp"
}
check_screen() {
    g++ -std=c++20 -O1 -I"$app" "$ci/screen.cpp" -o "$tmp/screen"
    "$tmp/screen"
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json" "$ci/../v2310/menu-defaults.json"
}
ps5lm_parallel check_model check_screen check_menu
python3 -c 'import sys;sys.path.insert(0,sys.argv[1]);import client;print(client.tests())' "$ci" | node
echo "V23.final verification complete"
