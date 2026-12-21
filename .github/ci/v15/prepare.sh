#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$ci/0116-v15.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
python3 - "$llama" "$tmp" "$ci" <<'PY'
from pathlib import Path
import sys
root,tmp,ci=map(Path,sys.argv[1:])
app=Path('ps5/app/main.cpp')
s=app.read_text()
for old,new in (('boot version=14 ','boot version=15 '),('V14 package:','V15 package:'),('V14 draft candidates=','V15 draft candidates=')):
    assert s.count(old)==1,old
    s=s.replace(old,new)
app.write_text(s)
PY
