#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$llama/include/llama.h" "$tmp/public-api.h"
p=patches/0135-v23-14.patch
cp "$ci/0135-v23-14.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
cmp "$tmp/public-api.h" "$llama/include/llama.h"
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
python3 "$ci/profile.py" "$app"
grep -Fq "boot version=23.14 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.14 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'screen_final::model_status(' "$app/main.cpp"
grep -Fq 'screen_final::memory_message(' "$app/main.cpp"
grep -Fq 'screen_final::take_load(' "$app/main.cpp"
grep -Fq 'startup2313 wake=' "$app/stats.cpp"
cd "$tmp"
sed -n '/^enum class Setting :/,/^#include "groups.inc"/p' "$app/dashboard.cpp" > navigation.inc
python3 "$ci/test.py" "$llama"
g++ -std=c++17 -I"$llama/ggml/include" -I"$llama/include" -I"$llama/src" -fsyntax-only "$llama/src/llama-model-loader.cpp"
g++ -std=c++17 -O1 -I. -I"$llama/ggml/include" -I"$llama/src" "$ci/upload.cpp" -o uploads
./uploads
g++ -std=c++20 -O1 -I. -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o menu14
./menu14 "$ci/../v2313/menu-defaults.json"
echo 'PS5LM V23.14 host checks passed'
