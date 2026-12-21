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
