#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
cd "$tmp"
sed -n '/^enum class Setting :/,/^#include "groups.inc"/p' "$app/dashboard.cpp" > navigation.inc
python3 "$ci/test.py" "$llama"
g++ -std=c++17 -I"$llama/ggml/include" -I"$llama/include" -I"$llama/src" -fsyntax-only "$llama/src/llama-model-loader.cpp"
g++ -std=c++17 -O1 -I. -I"$llama/ggml/include" -I"$llama/src" "$ci/upload.cpp" -o uploads
./uploads
g++ -std=c++20 -O1 -I. -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o menu14
./menu14 "$ci/../v2313/menu-defaults.json"
echo 'PS5LM V23.14 host checks passed'
