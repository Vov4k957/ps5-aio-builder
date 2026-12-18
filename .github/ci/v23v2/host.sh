#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$(realpath "$1"); llama=$(realpath "$2"); vendor=$(realpath "$3")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
cd "$tmp"
cp "$llama"/ggml/include/ps5lm-{v13,v15,v22,v23,final,bench2}.h .
sed -i 's@/data/PS5LM/@@g' ps5lm-v22.h
sed -n '/^enum class Setting :/,/^#include "groups.inc"/p' "$app/dashboard.cpp" > navigation.inc
g++ -std=c++20 -O1 -I. -I"$app" "$ci/check.cpp" -o check
./check
g++ -std=c++17 -O1 -pthread -I. "$ci/../v23/request.cpp" -o request
PS5LM_QUANT=stats ./request quant-v22.tsv 2>flow.log
python3 "$ci/../v23/analyze.py" selftest quant-v22.tsv
python3 "$ci/verify.py"
python3 "$ci/../v2310/swift.py" --test
g++ -std=c++17 -O1 -pthread -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/../v23final/test.cpp" -o model
./model "$tmp"
g++ -std=c++17 -O1 -pthread -I"$llama/tools/server" "$ci/file.cpp" -o filecheck
./filecheck
g++ -std=c++20 -O1 -I"$app" "$ci/../v23final/screen.cpp" -o screen
./screen
g++ -std=c++20 -O1 -I"$app" -I"$vendor" "$ci/../v23final/menu.cpp" "$app/settings.cpp" -o menu
./menu "$ci/menu-defaults.json" "$ci/../v2310/menu-defaults.json"
