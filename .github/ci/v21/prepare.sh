#!/usr/bin/env bash
# Keep the V20 regressions intact. The optional diagnostic build replaces the default job.
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
[[ "$(git -C "$llama" rev-parse HEAD)" == d2bceda3de6d61429b885f4f012bc983c6dcfd50 ]]
cp "$ci/0122-v21.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/version.py"
grep -q 'PS5V21 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'sampling task=%d temp=' "$llama/tools/server/server-context.cpp"
grep -q 'reasoning_end task=%d applied=' "$llama/tools/server/server-context.cpp"
grep -Fq '"/v1/chat/completions/control"' "$llama/tools/server/server.cpp"
grep -Fq 'get_slot_by_cmpl_id(task.params.control_cmpl_id)' "$llama/tools/server/server-context.cpp"
grep -Fq '"reasoning_control"' "$llama/tools/server/server-common.cpp"
