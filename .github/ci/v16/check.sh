#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
python3 - "$llama" "$tmp" "$ci" <<'PY'
from pathlib import Path
import sys
root,tmp,ci=map(Path,sys.argv[1:])
def extract(name,source,start,end):
    s=source.read_text()
    i=s.index(start)
    (tmp/name).write_text(s[i:s.index(end,i)]+'\n')
extract('models.inc',root/'tools/server/server-context.cpp','static json get_res_model_info(', 'static json get_res_props(')
extract('lru.inc',root/'src/llama-moe-cache.cpp','struct moe_cache_lru {','// gate, up, down or gate_up, down')
extract('pins.inc',ci.parent/'v14/test.cpp','struct Point {','static void hints()')
PY
cd "$tmp"
flags=(-std=c++17 -O1 -pthread -I. -I"$llama/ggml/include" -I"$llama/tools/server" -I"$llama/vendor")
g++ "${flags[@]}" "$ci/../v15/test.cpp" -o regression
./regression 2>regression.log || { tail -60 regression.log; exit 1; }
grep -q 'reason=checksum' regression.log
grep -q 'path=local' regression.log
g++ "${flags[@]}" -Wall -Wextra -Werror "$ci/test.cpp" -o check
timeout 35 ./check 2>trace || { tail -60 trace; exit 1; }
for reason in ftp_begin draft_io ftp_end size rename cancelled; do
    grep -q "result=$reason " trace
done
test "$(grep -c ' cancel_write ' trace)" -eq 3
grep -q 'cancel_to_release_us=' trace
python3 "$ci/wire.py" "$ci" "$app" "$llama" 2>wire.log || { tail -60 wire.log; exit 1; }
grep -q 'read=0 path=ftp port=' wire.log
echo "V16 host checks passed"
