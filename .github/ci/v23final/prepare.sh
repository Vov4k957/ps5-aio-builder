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
