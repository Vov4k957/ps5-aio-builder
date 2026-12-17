#!/usr/bin/env bash
# Runs after the untouched v18 regression suite. Upstream PS5LM #133 a9564efd
# supplies the optional FTP stack, #162 29e670b2 the two attention lookups.
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
server="$llama/tools/server"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
[[ "$(git -C "$llama" rev-parse HEAD)" == d2bceda3de6d61429b885f4f012bc983c6dcfd50 ]]
[[ "$(git -C third_party/ftpsrv rev-parse HEAD)" == dc45a4924789eb67905d5934eed3227b16e3dce8 ]]
if [[ "$PS5LM_V19_FTP" == fast ]]; then
    git apply --check "$ci/transport.patch"
    git apply "$ci/transport.patch"
    cp "$ci"/000[234]-*.patch patches/ftpsrv/
else
    test "$PS5LM_V19_FTP" = legacy
    sed -i 's/V18 disk_channel=/V19 disk_channel=/' "$app/prompt_cache_writer.cpp"
fi
cp "$ci/0120-v19.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 - "$app" "$llama" <<'PY'
from pathlib import Path
import json,sys,os
app,llama=map(Path,sys.argv[1:])
variant={'enabled':'V19','disabled':'V19-control'}[os.environ['IQ_GRID_0109']]
main=app/'main.cpp'
s=main.read_text()
assert s.count('boot version=18 ctx=')==1
s=s.replace('boot version=18 ctx=', 'boot version=19 grid='+os.environ['IQ_GRID_0109']+' ftp='+os.environ['PS5LM_V19_FTP']+' ctx=')
main.write_text(s.replace('V18 package:', 'V19 package:').replace('V18 draft candidates=', 'V19 draft candidates='))
param=app/'sce_sys/param.json'
meta=json.loads(param.read_text())
assert meta['titleId']=='PPSA99575'
meta['localizedParameters']['en-US']['titleName']='PS5LM '+variant
param.write_text(json.dumps(meta,indent=2)+'\n')
k=(llama/'src/llama-memory-hybrid-idx.cpp').read_text().split('void llama_memory_hybrid_idx_context::set_input_kpool(',1)[1].split('\n}',1)[0]
assert k.count('get_mem_attn()->get_cells(s).ext_get(c)')==2
assert 'get_mem_idx()->get_cells(s).ext_get(c)' not in k and 'inc_hit = true;' in k
PY
grep -q 'PS5V19 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'V19 missing KV' "$server/server-context.cpp"
grep -q 'V19 disk_channel=' "$app/prompt_cache_writer.cpp"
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
