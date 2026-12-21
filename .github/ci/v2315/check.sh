#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
bash -n scripts/build-app.sh
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
for name in monocypher monocypher-ed25519; do
    gcc -O2 -std=c99 -c "$app/$name.c" -o "$name.o"
done
g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/test.cpp" "$app/settings.cpp" monocypher*.o -o test15
./test15
python3 "$ci/test.py" "$app/profile11.hpp"
echo 'PS5LM V23.15 signed profiles, lease and restore OK'
