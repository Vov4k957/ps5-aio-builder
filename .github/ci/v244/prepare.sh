#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
python3 "$ci/install.py" "$PWD" "$GITHUB_WORKSPACE/PS5LM-V24-client.zip"
bash scripts/apply-patches.sh "$PWD/third_party/llama.cpp" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
