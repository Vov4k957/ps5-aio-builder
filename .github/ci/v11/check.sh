#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$1
llama=$2
tmp=$3
server=$llama/tools/server
# Compare the real slot codecs, with small buffers instead of a running GPU.
python3 - "$tmp" "$server/server-context.cpp" <<'PY'
from pathlib import Path
import sys
tmp=Path(sys.argv[1])
for version,path in [('v10',tmp/'context-v10.cpp'),('v11',Path(sys.argv[2]))]:
    src=path.read_text()
    start=src.index('    static constexpr uint32_t SLOT_CKPT_MAGIC')
    end=src.index('    // the live draft state follows',start)
    (tmp/f'slot-{version}.inc').write_text(src[start:end])
PY
for name in ssd slot; do
    c++ -std=c++17 -pthread -O1 -I"$server" -I"$tmp" "$ci/test-$name.cpp" -o "$tmp/test-$name"
    "$tmp/test-$name"
done
c++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/test-profile.cpp" "$app/settings.cpp" -o "$tmp/test-profile"
"$tmp/test-profile"
