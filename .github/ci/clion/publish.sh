#!/usr/bin/env bash
set -euo pipefail
s=.ps5ide
trap 'rm -f -- "$s/data.zip"' EXIT
docker exec ps5lm-build bash -ec 'python3 -ISB "$GITHUB_WORKSPACE/.github/ci/clion/snapshot.py" export'
printf '%s' "$IDE_RECIPIENT" | node .github/ci/clion/envelope.cjs seal "$s/data.zip" > "$s/private.tmp"
mv "$s/private.tmp" PS5LM-CLion.sealed
sha256sum PS5LM-CLion.sealed >> "$GITHUB_STEP_SUMMARY"
