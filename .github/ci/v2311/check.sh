#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
p=patches/0131-v23-11.patch
cp "$ci/0131-v23-11.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
sed "s/grid=enabled ftp=fast/grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP/g" "$ci/app.patch" > "$tmp/app.patch"
git apply --check "$tmp/app.patch"
git apply "$tmp/app.patch"
python3 "$ci/profile.py" "$app"
grep -Fq "boot version=23.11 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.11 run=' "$llama/ggml/include/ps5lm-v13.h"
bash "$ci/host.sh" "$app" "$llama" "$tmp"
