#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$PWD/ps5/app
llama=$PWD/third_party/llama.cpp
export PYTHONDONTWRITEBYTECODE=1
p=patches/0130-v23-final-v2.patch
python3 "$ci/engine.py" "$llama" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT
sed "s/grid=enabled ftp=fast/grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP/g" "$ci/app.patch" > "$tmp"
git apply --check "$tmp"
git apply "$tmp"
cp "$ci/groups.inc" "$app/"
python3 "$ci/profile.py" "$app"
grep -Fq 'boot version=23.final-v2 grid=' "$app/main.cpp"
grep -Fq 'PS5V23.final-v2 run=' "$llama/ggml/include/ps5lm-v13.h"
bash "$ci/host.sh" "$app" "$llama" "$llama/vendor"
echo "PS5LM V23.final-v2 verification complete"
