#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ci=$(cd "$(dirname "$0")" && pwd)
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
p=patches/0138-v24-3.patch
python3 "$ci/engine.py" "$llama" "$p"
git -C "$llama" apply --check "$PWD/$p"
bash scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/install.py" "$PWD"
grep -Fq 'PS5V24.3 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq "boot version=24.3 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'b2310::work.v24.accept(' "$llama/tools/server/server-context.cpp"
grep -Fq 'ps5lm-block2.h' "$llama/common/speculative.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
for name in monocypher monocypher-ed25519; do
    gcc -std=c99 -O1 -c "$app/$name.c" -o "$name.o"
done
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" "$ci/test.cpp" "$app/settings.cpp" monocypher*.o -o test
./test schema.tsv
./test
g++ -std=c++17 -pthread -O1 -I"$llama/ggml/include" "$ci/test_engine.cpp" -o metrics
./metrics
python3 "$ci/bundle.py" schema.tsv PS5LM-V24-client
python3 "$ci/test.py" PS5LM-V24-client
node --check history.mjs
node --check wire.mjs
cp "$ci/test.mjs" PS5LM-V24-client/
node PS5LM-V24-client/test.mjs
cp PS5LM-V24-client.zip "$GITHUB_WORKSPACE/PS5LM-V24-client.zip"
echo 'PS5LM V24.1-3 joint profile, memory, DFlash accounting and Qwen client OK'
