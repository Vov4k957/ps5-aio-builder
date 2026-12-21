#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
node "$ci/test.mjs"
source "$ci/../fast/parallel.sh"
check_prefix() {
    g++ -std=c++17 -O2 -pthread -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/view"
    "$tmp/view"
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v232/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json"
}
ps5lm_parallel check_prefix check_menu
echo "V23.3 checks passed"
