#!/usr/bin/env bash
# Host side. Only an explicitly configured recipient enables recording.
set -euo pipefail
s=.ps5ide
mkdir -p "$s/bin" "$s/rows"
install -m 755 .github/ci/clion/ccache.sh "$s/bin/ccache"
git show "$GITHUB_SHA:.github/workflows/ps5lm-context.yml" > "$s/workflow"
python3 -I -B - <<'PY'
import os,json,pathlib
fields=['GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_REPOSITORY','PS5LM_VARIANT','PS5LM_COLD','IQ_GRID_0109','PS5LM_V19_FTP','IMAGE_ABI']
pathlib.Path('.ps5ide/build.json').write_text(json.dumps({key:os.environ[key] for key in fields}))
PY
touch "$s/ready"
