#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
cd "$tmp"
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" "$app/settings.cpp" -o test13
./test13
python3 "$ci/test.py"
echo 'PS5LM V23.13 host checks passed'
