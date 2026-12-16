#!/usr/bin/env bash
# Apply only after the v14 baseline checks. Preserve the last packaged profile.
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
test "$(git hash-object "$ci/../v12/menu-defaults.json")" = 8434ce861cb3b7713381a5fee7647e6a488e4349
cp "$ci/0116-v15.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 - "$llama" "$tmp" "$ci" <<'PY'
from pathlib import Path
import sys
root,tmp,ci=map(Path,sys.argv[1:])
app=Path('ps5/app/main.cpp')
s=app.read_text()
for old,new in (('boot version=14 ','boot version=15 '),('V14 package:','V15 package:'),('V14 draft candidates=','V15 draft candidates=')):
    assert s.count(old)==1,old
    s=s.replace(old,new)
app.write_text(s)
# Run the actual response builders and planner, and rerun full-list recovery
# with the v15 writer. No PS5 driver, model or proprietary data required.
server=(root/'tools/server/server-context.cpp').read_text()
moe=(root/'src/llama-moe-cache.cpp').read_text()
pins=(ci.parent/'v14/test.cpp').read_text()
def extract(name,src,start,end):
    a=src.index(start)
    (tmp/name).write_text(src[a:src.index(end,a)]+'\n')
extract('models.inc',server,'static json get_res_model_info(', 'static json get_res_props(')
extract('lru.inc',moe,'struct moe_cache_lru {','// gate, up, down or gate_up, down')
extract('pins.inc',pins,'struct Point {','static void hints()')
check=server[server.index('    void create_checkpoint('):server.index('    // checkpoints are appended')]
assert check.index('writer11.skip(')<check.index('writer11.finish()')
assert 'slot.perf15.generated(' in server and 'stats.n_prompt_cached,stats.n_prompt_processed' in server
assert 'ps5lm_kv' in server and 'session_key(' in server
assert 'check_header15(' in (root/'tools/server/server-slot-sched.cpp').read_text()
assert (root/'tools/server/server-task.cpp').read_text().count('finish task=%d stream=')==2
PY
g++ -std=c++17 -O1 -pthread -I"$tmp" -I"$llama/ggml/include" -I"$llama/tools/server" -I"$llama/vendor" "$ci/test.cpp" -o "$tmp/check"
cd "$tmp"
./check 2>trace || { cat trace; exit 1; }
grep -q 'phase=prefill .*valid=1' trace
grep -q 'phase=decode .*valid=1' trace
if grep -q 'valid=0' trace; then cat trace; exit 1; fi
grep -q 'reason=checksum' trace
grep -q 'chunks=5 .*max_io_us=.*thread_cpu_us=' trace
grep -q 'cancelled=1 first=0' trace
echo "V15 host checks passed"
