#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
cp "$ci/0121-v20.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 - <<'PY'
from pathlib import Path
import json, os
app=Path('ps5/app')
main=app/'main.cpp'
s=main.read_text()
assert s.count("boot version=19 grid=")==1
main.write_text(s.replace("boot version=19 grid=","boot version=20 grid=").replace("V19 package:", "V20 package:").replace("V19 draft candidates=", "V20 draft candidates="))
p=app/'sce_sys/param.json'
meta=json.loads(p.read_text())
title=meta['localizedParameters']['en-US']
suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
assert meta['titleId']=='PPSA99575' and title['titleName']=='PS5LM V19'+suffix
title['titleName']='PS5LM V20'+suffix
p.write_text(json.dumps(meta,indent=2)+'\n')
PY
grep -q 'PS5V20 run=' "$llama/ggml/include/ps5lm-v13.h"
grep -q 'turn_edge task=' "$llama/tools/server/server-context.cpp"
bash "$ci/host.sh" "$llama"
