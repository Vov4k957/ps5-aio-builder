#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
source "$ci/../fast/parallel.sh"
check_model() {
    g++ -std=c++17 -O1 -pthread -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/model"
    "$tmp/model" "$tmp"
}
check_screen() {
    g++ -std=c++20 -O1 -I"$app" "$ci/screen.cpp" -o "$tmp/screen"
    "$tmp/screen"
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o "$tmp/menu"
    "$tmp/menu" "$ci/menu-defaults.json" "$ci/../v2310/menu-defaults.json"
}
ps5lm_parallel check_model check_screen check_menu
python3 -c 'import sys;sys.path.insert(0,sys.argv[1]);import client;print(client.tests())' "$ci" | node
echo "V23.final verification complete"
