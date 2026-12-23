#!/usr/bin/env bash
# Executed in the compiler container. The host accepts only hex digests.
set -euo pipefail
export LC_ALL=C
ci="$GITHUB_WORKSPACE/.github/ci"
wrapper="$ci/fast-build.sh"
native=scripts/test-native-build.sh
legacy=$(bash "$wrapper" key "$native")
packages=$(dpkg-query -W | sort | sha256sum | cut -d' ' -f1)
# Keep every instruction through the RADV build, excluding only the title
# tail (including browser UI, ELF inspection and package metadata).
[[ $(grep -c '^# make libc already built' "$native") == 1 ]]
[[ $(grep -c '^  title)' "$wrapper") == 1 ]]
helpers=$(cd "$ci/fast" && sha256sum Dockerfile native.py native.sh stages.py parallel.sh driver-key.sh | sha256sum | cut -d' ' -f1)
abi=$(
    {
        printf '%s\n' "$packages" "$BUILD_JOBS"
        clang --version
        "$LLVM_CONFIG" --version
        meson --version
        ccache --version
        sed '/^# make libc already built/,$d' "$native" | sha256sum
        sed '/^  title)/,$d' "$wrapper" | sha256sum
        printf '%s\n' "$helpers"
        for item in patches/mesa/*.patch patches/sdk/*.patch patches/sdk/BASE docker/Dockerfile docker/packages.txt; do
            if [[ -f $item ]]; then sha256sum "$item"; fi
        done
    } | sha256sum | cut -d' ' -f1
)
printf '%s %s %s\n' "$abi" "$legacy" "$helpers"
