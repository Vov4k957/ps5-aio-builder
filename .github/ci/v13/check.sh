#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"

# Reuse the production record/free/sync and prefix logic. The test substitutes
# a deterministic device and disk-independent model stubs for the PS5 runtime.
python3 - "$llama" "$tmp" <<'PY'
from pathlib import Path
import sys
root, tmp = map(Path, sys.argv[1:])
vk = (root/'ggml/src/ggml-vulkan/ggml-vulkan.cpp').read_text()
def extract(name):
    start = vk.index('static void ggml_backend_vk_' + name + '(')
    return vk[start:vk.index('\n}',start)+2]
(tmp/'vk.inc').write_text('\n'.join(map(extract, ('event_record','device_event_free','device_event_synchronize')))+'\n')
server = (root/'tools/server/server-context.cpp').read_text()
i = server.index('    void recovery13(')
(tmp/'recovery.inc').write_text(server[i:server.index('    bool disk_points11()',i)])
PY
g++ -std=c++17 -pthread -I"$ui/src" "$ui/src/gfx/font.cpp" -I"$llama/vendor" -I"$tmp" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/host-test"
(cd "$tmp" && ./host-test 2>sample.log) || { cat "$tmp/sample.log" >&2; exit 1; }
grep -Fq 'verified=0 reason=checksum' "$tmp/sample.log"
grep -Fq 'pos=5/6,4/5,3/5,3/4,3/3,2/2,1/2' "$tmp/sample.log"
grep -Fq 'resident=1 batch_limit=1 no_table=1' "$tmp/sample.log"
grep -Fq 'read_peak_B=' "$tmp/sample.log"
grep -Fq 'sync_bank_peak_B=' "$tmp/sample.log"
