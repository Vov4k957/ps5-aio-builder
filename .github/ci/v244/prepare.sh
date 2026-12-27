#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
python3 "$ci/install.py" "$PWD"
bash scripts/apply-patches.sh "$PWD/third_party/llama.cpp" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
# Generate against the final Swift/LoRA sources. Keep 0108, 0109 and 0110 intact.
python3 "$ci/hardening/install.py" "$PWD"
bash scripts/apply-patches.sh "$PWD/third_party/llama.cpp" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
# Publish only the declarative ABI. No controller or desktop executable.
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
# Exercise the exact R6 writer and address map emitted by this build.
python3 "$ci/experts/smoke.py" "$llama/ggml/include"
g++ -std=c++20 -O1 -I"$llama/ggml/include" -I"$app" smoke.cpp -o check-experts
./check-experts
g++ -std=c++20 -O1 -I"$llama/ggml/include" -I"$tmp" "$ci/ple-check.cpp" -o check-ple
./check-ple
# Export the choices used by the final title. Link refuses unrecognised layouts.
g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v243/export-schema.cpp" -o export-schema
./export-schema
cp "$ci/owner.pub" .
python3 - "$GITHUB_WORKSPACE/PS5LM-Link-interface.zip" "$app/profile11.inc" <<'PYTHON'
import hashlib,json,pathlib,sys,zipfile
schema=pathlib.Path('schema.tsv').read_bytes()
sha=hashlib.sha256(schema).hexdigest()
if f'{{"menu_sha256","{sha}"}}' not in pathlib.Path(sys.argv[2]).read_text():
    raise SystemExit("Link menu differs from the pinned schema advertised by the title")
with zipfile.ZipFile(sys.argv[1],"x",zipfile.ZIP_DEFLATED) as z:
    z.write("schema.tsv")
    z.write("owner.pub")
    z.writestr("interface.json",json.dumps(dict(version=1,schema="A3",settings=70,lease=True,sha256=sha)))
PYTHON
