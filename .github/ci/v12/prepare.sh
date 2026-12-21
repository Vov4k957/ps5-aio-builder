#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=ps5/app
llama="$PWD/third_party/llama.cpp"
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git apply --check "$ci/profile.patch"
git apply "$ci/profile.patch"
python3 "$ci/menu_defaults.py" --header "$app/menu-defaults.inc"
if grep -nE 'app-args[.]txt|env[.]txt|[.]v11-(ok|next)|/app0/config/' "$app"/{main.cpp,dashboard.cpp,settings.cpp,profile11.inc}; then
    echo 'Unexpected legacy configuration source in menu build' >&2
    exit 1
fi
cp "$ci/0112-paired.patch" "$ci/0113-dflash-rows.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -Fq 'LLAMA_LAYER_INPUT_ATTN_MIX' "$llama/src/models/qwen4exp.cpp"
grep -Fq 'llama_set_embeddings_layer_inp_for_draft' "$llama/common/speculative.cpp"
grep -Fq 'PS5TRACE pair_save' "$server/server-context.cpp"
