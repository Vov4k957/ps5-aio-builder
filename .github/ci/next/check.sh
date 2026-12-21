#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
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
