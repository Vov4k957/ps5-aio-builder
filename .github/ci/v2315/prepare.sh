#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
p=patches/0136-v23-15.patch
cp "$ci/0136-v23-15.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -Fq 'PS5V23.15 run=' "$llama/ggml/include/ps5lm-v13.h"
python3 "$ci/install.py" "$PWD"
grep -Fq "boot version=23.15 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'screen_final::model_status(' "$app/main.cpp"
grep -Fq 'restart2313::reserve()' "$app/main.cpp"
