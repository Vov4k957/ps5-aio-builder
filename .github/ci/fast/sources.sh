#!/usr/bin/env bash
# One shallow fetch includes the five exact PR bases used by preflight.
set -euo pipefail
ci="$GITHUB_WORKSPACE/.github/ci/fast"
source "$ci/parallel.sh"
source "$ci/pins.sh"
git init -q
git config --global --add safe.directory "$PWD"
fetch_source() {
    git fetch --no-tags --depth=1 "$up" "$upstream" "$base" "$plan" "$prefix" "$iq" "$warm"
    git checkout -q --detach "$upstream"
    test "$(git rev-parse HEAD)" = "$upstream"
    for commit in "$base" "$plan" "$prefix" "$iq" "$warm"; do
        test "$(git rev-parse --verify "$commit^{commit}")" = "$commit"
    done
    git submodule update --init --depth 1 --jobs 3
    git submodule foreach --quiet 'test "$(git rev-parse HEAD)" = "$sha1"'
}
fetch_ui() {
    local expected=88c4eae05d497b4c3a27f0d073d8e378bab9b48ac641eb524c7ee83cff416360
    local dest="$GITHUB_WORKSPACE/.ci-cache/downloads/ui.tar.gz"
    if ! printf '%s  %s\n' "$expected" "$dest" | sha256sum --check --status 2>/dev/null; then
        mkdir -p "$(dirname "$dest")"
        curl -fL --retry 3 'https://huggingface.co/buckets/ggml-org/llama-ui/resolve/b12641/dist.tar.gz?download=true' -o "$dest.part"
        printf '%s  %s\n' "$expected" "$dest.part" | sha256sum --check --status
        mv -f "$dest.part" "$dest"
    fi
    cp "$dest" /tmp/ui.tar.gz
    printf '%s  %s\n' "$expected" /tmp/ui.tar.gz | sha256sum --check
}
ps5lm_parallel fetch_source fetch_ui
