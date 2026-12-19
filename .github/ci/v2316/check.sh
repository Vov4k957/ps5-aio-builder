#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
p=patches/0137-v23-16.patch
cp "$ci/0137-v23-16.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
python3 "$ci/install.py" "$PWD"
grep -Fq 'PS5V23.16 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq "boot version=23.16 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'publish_ready16 || high23' "$app/main.cpp"
grep -Fq 'sweep.confirmed(' "$app/main.cpp"
grep -Fq 'identity232::identify(files232' "$llama/tools/server/server-context.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
g++ -std=c++17 -pthread -O1 -I"$llama/tools/server" -I"$llama/ggml/include" "$ci/test.cpp" -o test16
./test16
python3 "$ci/../v2315/test.py" "$app/profile11.hpp"
echo 'PS5LM V23.16 DFlash2 selection, verification and recovery OK'
