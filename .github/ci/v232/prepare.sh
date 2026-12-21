#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
python3 "$ci/engine.py" "$llama" patches/0125-v23-2.patch
git -C "$llama" apply --check "$PWD/patches/0125-v23-2.patch"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.2 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.2 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'files232 full=' "$llama/tools/server/server-context.cpp"
grep -Fq 'policy232::better' "$llama/tools/server/server-slot-sched.cpp"
base="$PWD/patches/0043-server-cache-disk-fast-io.patch"
