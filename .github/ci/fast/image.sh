#!/usr/bin/env bash
# Runner only. No credentials, source files or user data enter the saved image.
set -euo pipefail
cd "$GITHUB_WORKSPACE"
file=.github/ci/fast/Dockerfile
recipe=$(sha256sum "$file" | cut -d' ' -f1)
store="$RUNNER_TEMP/ps5lm-image"
tag="ps5lm-ci:$recipe"
mkdir -p "$store"
restore() {
    [[ -s "$store/image.tar.zst" && -f "$store/digest" ]] || return 1
    local digest
    digest=$(cat "$store/digest") || return 1
    [[ $digest =~ ^[0-9a-f]{64}$ ]] || return 1
    printf '%s  %s\n' "$digest" "$store/image.tar.zst" | sha256sum --check --status || return 1
    # Docker can stream zstd directly. Avoid piping the expanded image
    # through both the CLI and the daemon. Verify bytes before loading.
    docker image load --quiet --input "$store/image.tar.zst" || return 1
    [[ $(docker image inspect -f '{{index .Config.Labels "org.ps5lm.ci.recipe"}}' "$tag") == "$recipe" ]]
}
if [[ ${PS5LM_COLD:-false} != true ]] && restore; then
    echo "Reusing the verified toolchain image"
else
    docker build --build-arg "RECIPE=$recipe" -t "$tag" - < "$file"
    if [[ ${PS5LM_COLD:-false} != true ]]; then
        if docker save "$tag" | zstd -q -T2 -1 -f -o "$store/image.tar.zst"; then
            sha256sum "$store/image.tar.zst" | cut -d' ' -f1 > "$store/digest"
            echo 'exported=true' >> "$GITHUB_OUTPUT"
        else
            echo "::warning::Image export unavailable, using local build"
        fi
    fi
fi
[[ $(docker image inspect -f '{{index .Config.Labels "org.ps5lm.ci.recipe"}}' "$tag") == "$recipe" ]]
echo "Toolchain image ready after ${SECONDS}s"
# Use the original job paths for compiler cache compatibility. No mounted
# Docker socket or runner credentials. Keep all generated files runner-owned.
ws=/__w/ps5-aio-builder/ps5-aio-builder
mkdir -p ps5lm
docker run -d --rm --name ps5lm-build --cpus 4 --user "$(id -u):$(id -g)" \
    --mount "type=bind,src=$GITHUB_WORKSPACE,dst=$ws" --workdir "$ws/ps5lm" \
    -e GITHUB_WORKSPACE="$ws" -e HOME=/tmp/home -e RUNNER_TEMP=/tmp \
    -e LLVM_CONFIG -e BUILD_JOBS -e IQ_GRID_0109 -e PS5LM_VARIANT -e PS5LM_V19_FTP -e PS5LM_COLD \
    "$tag" sleep infinity
docker exec ps5lm-build bash -ec 'mkdir -p "$HOME"; clang --version; ccache --version; glslc --version'
abi=$(docker exec ps5lm-build bash -eo pipefail -c 'dpkg-query -W | LC_ALL=C sort | sha256sum | cut -d " " -f1')
[[ $abi =~ ^[0-9a-f]{64}$ ]]
echo "abi=$abi" >> "$GITHUB_OUTPUT"
