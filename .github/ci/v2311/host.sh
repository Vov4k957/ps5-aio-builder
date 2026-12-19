#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$(realpath "$1");llama=$(realpath "$2");cd "$3"
export PYTHONDONTWRITEBYTECODE=1
node "$ci/test.mjs"
python3 "$ci/verify.py" "$llama"
flags=(-std=c++17 -pthread -O1 -I"$llama/ggml/include" -I"$llama/tools/server")
source "$ci/../fast/parallel.sh"
check_requests() {
    g++ "${flags[@]}" "$ci/test.cpp" -o test11
    ./test11
}
check_time() {
    g++ "${flags[@]}" "$ci/../v23v2/file.cpp" -o clocks
    ./clocks
}
check_identity() {
    g++ "${flags[@]}" "$ci/../v23final/test.cpp" -o hash11
    ./hash11 "$PWD"
}
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v23final/menu.cpp" "$app/settings.cpp" -o menu11
    ./menu11 "$ci/menu-defaults.json" "$ci/../v2310/menu-defaults.json"
}
ps5lm_parallel check_requests check_time check_identity check_menu
echo 'PS5LM V23.11 host checks passed'
