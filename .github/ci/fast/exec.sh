#!/usr/bin/env bash
# Custom step shell. Keep the step script in a file so tools cannot consume
# subsequent commands on stdin. Return docker exec's exact status to Actions.
set -euo pipefail
docker exec -i ps5lm-build bash -eu -c '
    script=$(mktemp)
    trap "rm -f -- $script" EXIT
    cat > "$script"
    if [[ $1 == host ]]; then
        source "$GITHUB_WORKSPACE/.github/ci/fast/host-env.sh"
    fi
    bash --noprofile --norc -eo pipefail "$script" </dev/null
' ci-shell "${2:-host}" < "$1"
