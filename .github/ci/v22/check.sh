#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=$PWD/ps5/app
llama=$PWD/third_party/llama.cpp
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
[[ "$(git -C "$llama" rev-parse HEAD)" == d2bceda3de6d61429b885f4f012bc983c6dcfd50 ]]
sed "s/grid=enabled ftp=fast/grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP/g" "$ci/app.patch" > "$tmp/app.patch"
git apply --check "$tmp/app.patch"
git apply "$tmp/app.patch"
cp "$ci/0123-v22.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 - <<'PY'
import os,json
from pathlib import Path
p=Path("ps5/app/sce_sys/param.json")
data=json.loads(p.read_text())
title=data['localizedParameters']['en-US']
assert data['titleId']=='PPSA99575'
suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
assert title['titleName']=='PS5LM V21'+suffix
assert os.environ['PS5LM_VARIANT']=='V22'+suffix
assert len(list(Path('patches').glob('0109-*.patch')))==int(not suffix)
title['titleName']='PS5LM V22'+suffix
p.write_text(json.dumps(data,indent=2)+'\n')
PY
grep -Fq "boot version=22 grid=$IQ_GRID_0109 ftp=$PS5LM_V19_FTP" "$app/main.cpp"
grep -Fq 'PS5V22 run=' "$llama/ggml/include/ps5lm-v13.h"
bash "$ci/host.sh" "$app" "$llama" "$tmp"
