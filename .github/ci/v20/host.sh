#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama=$(cd "$1" && pwd)
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
python3 "$ci/../v19/extract.py" "$server" "$tmp" "$ci"
sed '/^struct server_prompt_cache {$/a\    int selected20=-1;' "$ci/../v19/cache.cpp" > cache.cpp
for test in "$ci/rotation.cpp" cache.cpp; do
    g++ -std=c++20 -O1 -pthread -I. -I"$server" -I"$llama/ggml/include" "${test}" -o test
    timeout 45 ./test 2>host.log || { tail -30 host.log; exit 1; }
done
echo 'V20 rotation and paired restore passed'
