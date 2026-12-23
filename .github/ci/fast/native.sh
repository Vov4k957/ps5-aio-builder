#!/usr/bin/env bash
set -euo pipefail
ci="$GITHUB_WORKSPACE/.github/ci/fast"
case "$1" in
    driver|title) ;;
    *) exit 2 ;;
esac
if [[ ${PS5LM_COLD:-false} == true ]]; then
    [[ $1 == title ]]
    export CCACHE_DISABLE=1
    exec bash scripts/test-native-build.sh
fi
export PS5LM_SHADER_CACHE="$GITHUB_WORKSPACE/.ci-cache/shaders"
export PS5LM_SHADER_WRAPPER="$ci/shader.py"
PS5LM_SHADER_ABI=$(dpkg-query -W | LC_ALL=C sort | sha256sum | cut -d' ' -f1)
export PS5LM_SHADER_ABI
python3 "$ci/native.py"
python3 "$ci/stages.py"
exec bash scripts/test-native-ci.sh "$1"
