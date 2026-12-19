#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd -P)
app=$1;llama=$2;tmp=$3
server=$llama/tools/server
cd "$tmp"
python3 "$ci/../v19/extract.py" "$server" "$tmp" "$ci"
python3 "$ci/fixture.py" "$ci"
source "$ci/../fast/parallel.sh"
check_cache() {
    for test in rotation.cpp cache.cpp "$ci/test.cpp"; do
        g++ -std=c++20 -O1 -pthread -I. -I"$server" -I"$llama/ggml/include" "$test" -o test
        timeout 60 ./test 2>host.log || { tail -30 host.log; exit 1; }
    done
}
check_profile() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" profile.cpp "$app/settings.cpp" -o profile
    ./profile
}
ps5lm_parallel check_cache check_profile
python3 "$ci/analyze.py" selftest
echo "V22 production cache selection, early pin, masks, accounting, sampling and menu tests passed"
