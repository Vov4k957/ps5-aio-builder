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
cp "$ci/0119-v18.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
vk="$llama/ggml/src/ggml-vulkan"
if [[ "$IQ_GRID_0109" == enabled ]]; then
    grep -q 'vk_buffer iq_grid_buf' "$vk/ggml-vulkan-types.h"
else
    test "$IQ_GRID_0109" = disabled
    if grep -q 'vk_buffer iq_grid_buf' "$vk/ggml-vulkan-types.h"; then exit 1; fi
fi
grep -q 'scratch_vk need=' "$vk/ggml-vulkan.cpp"
grep -q 'PS5V18 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'boot version=18 ' "$app/main.cpp"
grep -q 'full_save slot=' "$server/server-slot-sched.cpp"
grep -q 'full_load slot=' "$server/server-slot-sched.cpp"
grep -q 'llama_model_n_swa(model_dft) > 0' "$server/server-slot-sched.cpp"
grep -q 'keep_pair task=' "$server/server-context.cpp"
grep -q 'direct_view       == mctx->is_kpool_direct_view' "$llama/src/models/qwen4exp.cpp"
sed -n '/^void server_queue::pop_deferred_task(/,/^}/p' "$server/server-queue.cpp" > "$tmp/promote.inc"
python3 "$ci/extract.py" "$llama/src/llama-memory-hybrid-idx.cpp" "$app/main.cpp" "$tmp"
source "$ci/../fast/parallel.sh"
compile_kpool() {
    g++ -std=c++17 -O1 -I"$tmp" "$ci/kpool.cpp" -o "$tmp/kpool"
}
compile_cache() {
    g++ -std=c++20 -O1 -pthread -I"$server" -I"$tmp" -I"$app" -I"$llama/vendor" "$ci/test.cpp" "$app/settings.cpp" "$app/model_plan.cpp" -o "$tmp/test"
}
compile_profile() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v12/test-profile.cpp" "$app/settings.cpp" -o "$tmp/profile"
}
ps5lm_parallel compile_kpool compile_cache compile_profile
(cd "$tmp" && ./kpool && ./test && ./profile)
