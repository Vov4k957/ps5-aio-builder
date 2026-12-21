#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
p=patches/0138-v24-3.patch
python3 "$ci/engine.py" "$llama" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/install.py" "$PWD"
grep -Fq 'PS5V24.3 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq "boot version=24.3 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'b2310::work.v24.accept(' "$llama/tools/server/server-context.cpp"
grep -Fq 'ps5lm-block2.h' "$llama/common/speculative.cpp"
# The final Link interface exports the actual V24.4 menu after all overlays.
