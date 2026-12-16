#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$server/server-slot-sched.cpp" "$tmp/before.cpp"
cp "$ci/0111-cache-trace.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -Fq 'PS5TRACE request' "$server/server-context.cpp"
python3 - "$tmp" "$server/server-slot-sched.cpp" <<'PY'
from pathlib import Path
import sys
tmp=Path(sys.argv[1])
for label,source in [('before',tmp/'before.cpp'),('after',Path(sys.argv[2]))]:
    text=source.read_text()
    start=text.index('    const bool is_empty =',text.index('bool server_prompt_cache::load('))
    stop=text.index('        if (it_best == states.end()) {',start)
    (tmp/(label+'.inc')).write_text(text[start:stop])
PY
c++ -std=c++17 -O1 -I"$server" -I"$tmp" -I"$llama/common" -I"$llama/ggml/include" -I"$llama/vendor" \
    "$ci/test-trace.cpp" "$llama/common/json.cpp" -o "$tmp/test-trace"
"$tmp/test-trace"
