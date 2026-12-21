#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" "$ci/test.cpp" "$app/settings.cpp" monocypher*.o -o test
./test
g++ -std=c++17 -pthread -O1 -I"$llama/ggml/include" "$ci/test_engine.cpp" -o metrics
./metrics
python3 "$ci/test.py" PS5LM-V24-client
node --check history.mjs
node --check wire.mjs
cp "$ci/test.mjs" PS5LM-V24-client/
node PS5LM-V24-client/test.mjs
echo 'PS5LM V24.1-3 joint profile, memory, DFlash accounting and Qwen client OK'
