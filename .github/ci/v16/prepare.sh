#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
test "$(git hash-object "$ci/../v12/menu-defaults.json")" = 69a9162dabdc69c4561d9d1f3679111d91465160
cp "$app/profile11.hpp" "$tmp/"
python3 "$ci/../v12/menu_defaults.py" --header "$tmp/menu-defaults.inc"
cmp "$tmp/menu-defaults.inc" "$app/menu-defaults.inc"
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
cp "$ci/0117-v16.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -Fq 'boot version=16 ' "$app/main.cpp"
grep -Fq 'PS5V16 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'ps5lm_ssd::reuse_resume16(' "$llama/tools/server/server-context.cpp"
