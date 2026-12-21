#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
cd "$tmp"
# Compile both upstream streaming hash paths in isolation.
python3 - "$base" <<'PY'
from pathlib import Path
import sys
s='\n'.join(x[1:] for x in Path(sys.argv[1]).read_text().splitlines() if x.startswith('+'))
a=s.index("enum class disk_fast_hash_mode")
b=s.index("\n};",s.index("class disk_fast_hasher {",a))
Path("hash.h").write_text(s[a:b+3]+"\n")
PY
node "$ci/test-client.mjs"
source "$ci/../fast/parallel.sh"
check_menu() {
    g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/menu.cpp" "$app/settings.cpp" -o menu
    ./menu "$ci/menu-defaults.json"
}
check_engines() {
    for hw in 0 1; do
        g++ -std=c++17 -O2 -pthread -I. -I"$llama/ggml/include" -I"$llama/tools/server" -DSERVER_DISK_IO_HAS_X86_SSE42=$hw "$ci/test.cpp" -o unit
        ./unit
    done
}
ps5lm_parallel check_menu check_engines
echo 'V23.2 checks passed'
