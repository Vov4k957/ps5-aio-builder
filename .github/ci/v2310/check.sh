#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
source "$ci/../fast/parallel.sh"
check_policy() {
    g++ -std=c++17 -pthread -O1 -I"$llama/ggml/include" "$ci/test.cpp" -o "$tmp/test"
    "$tmp/test"
    python3 "$ci/swift.py" --test
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json" "$ci/../v236/menu-defaults.json"
}
ps5lm_parallel check_policy check_menu
echo "V23.7-10: host policy, rollback references, Swift sizing and menu migration passed"
