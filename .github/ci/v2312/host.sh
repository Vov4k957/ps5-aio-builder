#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$(realpath "$1"); llama=$(realpath "$2"); cd "$3"
export PYTHONDONTWRITEBYTECODE=1
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" "$app/settings.cpp" -o test12
./test12
python3 "$ci/test.py"
echo 'PS5LM V23.12 host checks passed'
