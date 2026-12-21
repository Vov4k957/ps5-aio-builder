#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
cp "$ci/0118-v17.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -q 'boot version=17 ' "$app/main.cpp"
grep -q 'PS5V17 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'ps5lm_chat_tokens' "$app/stats.cpp"
grep -q 'ps5lm_task_tokens' "$server/server-context.cpp"
grep -q 'cache-disk-presave-ms' "$app/profile11.inc"
grep -q 'ps5lm_ssd::reuse_resume16' "$server/server-context.cpp"
grep -q 'PS5TRACE pair_save' "$server/server-context.cpp"
