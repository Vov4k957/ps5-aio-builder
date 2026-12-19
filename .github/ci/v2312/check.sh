#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$llama/include/llama.h" "$tmp/public-api.h"
p=patches/0132-v23-12.patch
cp "$ci/0132-v23-12.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
cp "$ci/../fast/0133-ci.patch" patches/
git -C "$llama" apply --check "$PWD/patches/0133-ci.patch"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
cmp "$tmp/public-api.h" "$llama/include/llama.h"
grep -Fq 'llama_sampler_min_p2312(' "$llama/ggml/include/ps5lm-minp2312.h"
sed "s/grid=enabled ftp=fast/grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP/g" "$ci/app.patch" > "$tmp/app.patch"
git apply --check "$tmp/app.patch"
git apply "$tmp/app.patch"
python3 "$ci/profile.py" "$app"
grep -Fq "boot version=23.12 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.12 run=' "$llama/ggml/include/ps5lm-v13.h"
bash "$ci/host.sh" "$app" "$llama" "$tmp"
