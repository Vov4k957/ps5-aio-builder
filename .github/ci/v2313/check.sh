#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$llama/include/llama.h" "$tmp/public-api.h"
p=patches/0134-v23-13.patch
cp "$ci/0134-v23-13.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
cmp "$tmp/public-api.h" "$llama/include/llama.h"
sed "s/grid=enabled ftp=fast/grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP/g" "$ci/app.patch" > "$tmp/app.patch"
git apply --check "$tmp/app.patch"
git apply "$tmp/app.patch"
python3 "$ci/profile.py" "$app"
grep -Fq "boot version=23.13 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.13 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'switch2313(cross_final' "$app/main.cpp"
grep -Fq 'restart2313::reserve()' "$app/main.cpp"
if grep -nE 'restart_confirm2312_|apply_pending|open_ui\(true\)|live2312::|menu2312|limit2312' \
    "$app"/{main.cpp,dashboard.cpp,dashboard.hpp} "$llama"/tools/server/{server-task.h,server-context.cpp} \
    "$llama"/common/speculative.{cpp,h}; then
    echo 'Legacy hot change or ambiguous controller path' >&2
    exit 1
fi
cd "$tmp"
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" "$app/settings.cpp" -o test13
./test13
python3 "$ci/test.py"
echo 'PS5LM V23.13 host checks passed'
