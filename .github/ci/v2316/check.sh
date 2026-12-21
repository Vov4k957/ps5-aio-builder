#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
cd "$tmp"
g++ -std=c++17 -pthread -O1 -I"$llama/tools/server" -I"$llama/ggml/include" "$ci/test.cpp" -o test16
./test16
python3 "$ci/../v2315/test.py" "$app/profile11.hpp"
echo 'PS5LM V23.16 DFlash2 selection, verification and recovery OK'
