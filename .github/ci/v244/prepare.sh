#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
python3 "$ci/install.py" "$PWD"
bash scripts/apply-patches.sh "$PWD/third_party/llama.cpp" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
# Publish only the declarative ABI. No controller or desktop executable.
app="$PWD/ps5/app"
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
# Export the choices used by the final title. Link refuses unrecognised layouts.
g++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/../v243/export-schema.cpp" -o export-schema
./export-schema
cp "$ci/owner.pub" .
python3 - "$GITHUB_WORKSPACE/PS5LM-Link-interface.zip" <<'PYTHON'
import hashlib,json,pathlib,sys,zipfile
schema=pathlib.Path('schema.tsv').read_bytes()
sha=hashlib.sha256(schema).hexdigest()
if sha!='e3130a8c15673c90c2ca1fb65f88a27e49bd2c4c2f4285f1c1ca2c175439a8c3':raise SystemExit("Link menu differs from the paired Windows build")
with zipfile.ZipFile(sys.argv[1],"x",zipfile.ZIP_DEFLATED) as z:
    z.write("schema.tsv")
    z.write("owner.pub")
    z.writestr("interface.json",json.dumps(dict(version=1,schema="A3",settings=70,lease=True,sha256=sha)))
PYTHON
