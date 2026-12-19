#!/usr/bin/env bash
# Run in the upstream Snapdragon CI image from the root of a clean CI workspace.
set -euo pipefail
mode=${1:?queue or fastrpc}
ci=$PWD/tablet
export LC_ALL=C
pin() { python3 -c 'import json,sys; print(json.load(open("tablet/sources.json"))[sys.argv[1]])' "$1"; }
check_ref() {
    local got
    got=$(git -c safe.directory="$PWD/$1" -C "$1" rev-parse HEAD)
    [[ $got == "$(pin "$2")" ]] || { echo "Wrong $2 revision $got"; exit 1; }
}
check_ref upstream base
flags=()
case "$mode" in
    queue) target=htp-v79; skel=build/ggml/src/ggml-hexagon ;;
    fastrpc)
        check_ref donor fast
        target=htp-mempool-v79; skel=build/bin
        flags=(-DGGML_HEXAGON_USE_MEMPOOL=ON) ;;
    *) exit 2 ;;
esac
if [[ $mode == fastrpc ]]; then
    python3 "$ci/prepare.py" upstream --fork donor
else
    python3 "$ci/prepare.py" upstream
fi
git config --global --add safe.directory "$PWD/upstream"
(
    cd upstream
    cp docs/backend/snapdragon/CMakeUserPresets.json .
    cmake --preset arm64-android-snapdragon-release -B build \
      -DCMAKE_INSTALL_RPATH='$ORIGIN;$ORIGIN/../lib' -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
      -DLLAMA_BUILD_NUMBER=13494 -DBUILD_SHARED_LIBS=ON \
      -DGGML_HEXAGON=ON -DGGML_OPENCL=OFF -DGGML_VULKAN=OFF -DGGML_BACKEND_DL=OFF \
      -DLLAMA_BUILD_TOOLS=ON -DLLAMA_BUILD_SERVER=ON -DLLAMA_BUILD_APP=OFF \
      -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_OPENSSL=OFF \
      -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TESTS=OFF "${flags[@]}"
    cmake --build build --parallel 3 --target "$target" llama-cli llama-bench llama-server
)
name="hex-v79-b13494-$mode"
mkdir -p out
python3 tablet/package.py "$name" "$mode" "upstream/$skel/libggml-htp-v79.so"
tar -czf "out/$name.tar.gz" "$name"
cd out
bytes=$(wc -c <"$name.tar.gz")
(( bytes > 0 && bytes <= 100000000 ))
sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
printf '%s bytes\n' "$bytes"
