#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
python3 "$ci/control.py" "$llama/common" "$tmp/budget.cpp"
g++ -std=c++20 -O1 -ffunction-sections -fdata-sections -Wl,--gc-sections -I"$llama/common" \
    "$tmp/budget.cpp" "$llama/common/trie.cpp" -o "$tmp/budget"
"$tmp/budget"
echo "V21 reasoning_end and token matcher checks passed ($PS5LM_VARIANT, grid=$IQ_GRID_0109)"
