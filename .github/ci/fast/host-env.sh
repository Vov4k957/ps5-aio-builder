# Sourced only by host tests. Never wrap the PS5 target toolchain.
if [[ ${PS5LM_COLD:-false} != true ]]; then
    fast_ci="$GITHUB_WORKSPACE/.github/ci/fast"
    host_bin="$GITHUB_WORKSPACE/.ci-cache/bin-host"
    mkdir -p "$host_bin"
    for frontend in g++ c++ clang++ clang gcc cc; do
        ln -sf "$fast_ci/test-compiler.py" "$host_bin/$frontend"
    done
    export PATH="$host_bin:$PATH"
    export CCACHE_DIR="$GITHUB_WORKSPACE/.ci-cache/host"
    export CCACHE_MAXSIZE=400M CCACHE_COMPILERCHECK=content CCACHE_NODIRECT=1
fi
