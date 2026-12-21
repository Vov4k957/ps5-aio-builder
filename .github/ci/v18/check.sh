#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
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
