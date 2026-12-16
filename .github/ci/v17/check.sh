#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
app="$PWD/ps5/app"
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
cp "$ci/0118-v17.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -q 'boot version=17 ' "$app/main.cpp"
grep -q 'PS5V17 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'ps5lm_chat_tokens' "$app/stats.cpp"
grep -q 'ps5lm_task_tokens' "$server/server-context.cpp"
grep -q 'cache-disk-presave-ms' "$app/profile11.inc"
grep -q 'ps5lm_ssd::reuse_resume16' "$server/server-context.cpp"
grep -q 'PS5TRACE pair_save' "$server/server-context.cpp"
python3 - "$server/server-slot-sched.cpp" "$tmp/plan.inc" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
i=s.index('enum class incr_load_mode')
j=s.index('\n}',s.index('incr_load_plan plan_incremental_load(',i))
Path(sys.argv[2]).write_text(s[i:j+2]+'\n')
PY
g++ -std=c++17 -O1 -I"$server" -I"$tmp" "$ci/test.cpp" -o "$tmp/t"
"$tmp/t"
g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v12/test-profile.cpp" "$app/settings.cpp" -o "$tmp/menu"
"$tmp/menu"
