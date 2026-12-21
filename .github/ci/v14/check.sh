#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
python3 - "$llama" "$tmp" <<'PY'
from pathlib import Path
import sys
root,tmp=map(Path,sys.argv[1:])
vk=(root/'ggml/src/ggml-vulkan/ggml-vulkan.cpp').read_text()
def extract(name):
    i=vk.index('static void ggml_backend_vk_'+name+'(')
    return vk[i:vk.index('\n}',i)+2]
(tmp/'vk.inc').write_text('\n'.join(map(extract,('event_record','event_wait','device_event_free','device_event_synchronize')))+'\n')
ctx=(root/'src/llama-context.cpp').read_text()
i=ctx.index('ggml_backend_event_synchronize(inject_src->ev_layer_inp_written.get())')
j=ctx.index('ggml_backend_event_wait(layer_inp_backend, ev_layer_inp_read.get())',i)
k=ctx.index('ggml_backend_event_record(ev_layer_inp_written.get()',j)
m=ctx.index('ggml_backend_event_record(inject_src->ev_layer_inp_read.get()',k)
n=ctx.index('ps5lm13::read_recorded(',m)
assert 'ggml_backend_event_synchronize(inject_src->ev_layer_inp_read.get())' in ctx[n:n+260]
http=(root/'tools/server/server-http.cpp').read_text()
assert 'health14 && ps5lm13::reject_fault(res,true)' in http
assert 'inference14 && ps5lm13::reject_fault(res,false)' in http
server=(root/'tools/server/server-context.cpp').read_text()
a=server.index('    void create_checkpoint(')
b=server.index('    // checkpoints are appended',a)
assert 'slot.pending13.poll' in server[a:b] and 'can_stage' in server[a:b]
assert 'create_checkpoint(slot, 0, lo, hi, false, false, true)' in server
assert 'trial14->add(' in server and 'stats().hints14.load' in (root/'src/llama-moe-cache.cpp').read_text()
PY
g++ -std=c++17 -O1 -pthread -I"$tmp" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/check"
(cd "$tmp" && ./check)
