#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$llama" rev-parse HEAD)" = d2bceda3de6d61429b885f4f012bc983c6dcfd50
python3 "$ci/engine.py" "$llama" patches/0125-v23-2.patch
git -C "$llama" apply --check "$PWD/patches/0125-v23-2.patch"
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 "$ci/app.py" "$app"
grep -Fq "boot version=23.2 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V23.2 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -Fq 'files232 full=' "$llama/tools/server/server-context.cpp"
grep -Fq 'policy232::better' "$llama/tools/server/server-slot-sched.cpp"
base="$PWD/patches/0043-server-cache-disk-fast-io.patch"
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
