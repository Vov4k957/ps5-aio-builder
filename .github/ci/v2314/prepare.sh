#!/usr/bin/env bash
set -euo pipefail
# The upstream host-test hunks do not apply to the production-only recipe.
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$llama/include/llama.h" "$tmp/public-api.h"
p=patches/0135-v23-14.patch
cp "$ci/0135-v23-14.patch" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
cmp "$tmp/public-api.h" "$llama/include/llama.h"
git apply --check --exclude=scripts/test-native-build.sh "$ci/app.patch"
git apply --exclude=scripts/test-native-build.sh "$ci/app.patch"
python3 "$ci/profile.py" "$app"
grep -Fq "boot version=23.14 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.14 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'screen_final::model_status(' "$app/main.cpp"
grep -Fq 'screen_final::memory_message(' "$app/main.cpp"
grep -Fq 'screen_final::take_load(' "$app/main.cpp"
grep -Fq 'startup2313 wake=' "$app/stats.cpp"
