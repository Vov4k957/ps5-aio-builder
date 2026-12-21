#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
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
