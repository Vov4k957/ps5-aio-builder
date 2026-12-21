#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
bash "$ci/host.sh" "$app" "$llama" "$llama/vendor"
echo "PS5LM V23.final-v2 verification complete"
