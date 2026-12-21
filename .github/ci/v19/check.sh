#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
python3 "$ci/extract.py" "$server" "$tmp" "$ci"
python3 "$ci/../v18/extract.py" "$llama/src/llama-memory-hybrid-idx.cpp" "$app/main.cpp" "$tmp"
cd "$tmp"
g++ -std=c++17 -O1 -I. "$ci/../v18/kpool.cpp" -o kpool
./kpool
g++ -std=c++20 -O1 -pthread -I. -I"$server" -I"$llama/ggml/include" "$ci/cache.cpp" -o cache
timeout 45 ./cache 2>cache.log || { tail -30 cache.log; exit 1; }
if [[ "$PS5LM_V19_FTP" == fast ]]; then
    python3 "$ci/wire.py" "$ci" "$app" "$llama" >wire.log 2>&1 || { tail -40 wire.log; exit 1; }
    grep -q 'read=0 path=ftp port=' wire.log
    grep -q 'V19 checkpoint port=.* mode=STOR' wire.log
fi
echo "V19 cache and transport checks passed ($PS5LM_V19_FTP)"
