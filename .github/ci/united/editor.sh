#!/usr/bin/env bash
# The SD checkout, Git database and build outputs stay on the disposable runner.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=a5c63da73b6171125435df3ba15d92b6390691c6
tree=3ac887b408ab82337c461bb492daa1fd1db96240

overlay() {
    test "$(git rev-parse HEAD)" = "$base"
    test "$(git rev-parse HEAD^{tree})" = "eed84a2d6690cf343356acdceaa0b493b07d56a7"
    git apply --index --whitespace=nowarn "$here/editor.patch"
    test "$(git write-tree)" = "$tree"
    cmp ps5/app/menu6.hpp "$here/../v244/hardening/menu6.hpp"
    bash -n scripts/build-app.sh
    bash -n scripts/setup-deps.sh
    sh scripts/bundle-webui.sh "$RUNNER_TEMP/united-web.html"
    test -s "$RUNNER_TEMP/united-web.html"
}
if [[ ${1:-} == overlay ]]; then
    overlay
    exit 0
fi
[[ $RUNNER_ENVIRONMENT == github-hosted && $RUNNER_OS == Linux && $RUNNER_ARCH == X64 ]]
sd="$RUNNER_TEMP/united-src"
out="$RUNNER_TEMP/united-editor"
mkdir "$sd" "$out"
cd "$sd"
git init -q
git fetch --no-tags --depth=1 https://github.com/Vov4k957/PS5SD.git "$base"
git checkout -q --detach "$base"
overlay
git submodule update --init --checkout --depth 1 third_party/stable-diffusion.cpp third_party/ftpsrv
git -C third_party/stable-diffusion.cpp submodule update --init --checkout --depth 1 ggml thirdparty/libwebp thirdparty/libwebm
git diff --exit-code --quiet --ignore-submodules=none
git submodule foreach --recursive --quiet 'test "$(git rev-parse HEAD)" = "$sha1"'
docker build --platform linux/amd64 --pull -t united-klein docker
# Distinct containers. No shared toolchain, object cache, RADV or model files.
docker run -i --rm --platform linux/amd64 --cpus 4 \
    -e PS5SD_VERIFY_TITLE=1 -e PS5SD_DISPLAY=0 -e PS5SD_FAST_CI=0 -e PS5SD_WEBM=ON \
    -e CCACHE_DISABLE=1 -e CMAKE_BUILD_PARALLEL_LEVEL=4 \
    -v "$sd:/src:ro" -v "$out:/output" \
    -v "$here/../v2315/crypto:/PS5LM/.github/ci/v2315/crypto:ro" \
    -w /work united-klein bash -euo pipefail -s <<'BUILD'
cp -a /src/. .
zlib=.deps/src/PS5_Vulkan/.deps/native/zlib/zlib-1.3.2.tar.gz
expected=bb329a0a2cd0274d05519d61c667c062e06990d72e125ee2dfa8de64f0119d16
release=https://github.com/madler/zlib/releases/download/v1.3.2/zlib-1.3.2.tar.gz
fossils=https://zlib.net/fossils/zlib-1.3.2.tar.gz
part=$(mktemp ./.zlib-XXXXXXXX)
trap "rm -f -- \"$part\"" EXIT
attempt=0
for url in "$release" "$fossils" "$release"; do
  attempt=$((attempt + 1))
  : > "$part"
  rc=0
  curl --disable --fail --silent --show-error --location --max-redirs 5 \
    --proto "=https" --proto-redir "=https" --connect-timeout 15 --max-time 90 \
    --max-filesize 4194304 --output "$part" "$url" || rc=$?
  bytes=$(wc -c < "$part")
  sum=$(sha256sum "$part")
  actual=${sum%% *}
  echo "zlib 1.3.2 $attempt/3 url=$url curl=$rc bytes=$bytes sha256=$actual"
  if [[ $rc == 0 && $actual == "$expected" ]]; then
    mkdir -p "${zlib%/*}"
    mv -- "$part" "$zlib"
    trap - EXIT
    break
  fi
  echo "Rejected zlib download, expected SHA-256 $expected" >&2
  if (( attempt == 3 )); then exit 1; fi
  sleep "$((attempt * 2))"
done
bash scripts/setup-deps.sh </dev/null
stamp=$(<.deps/src/PS5_Mesa/.git/ps5sd-patches)
[[ ${stamp%% *} == 985cdf85b619b9dbbdccce53e01e63d75f9fc98fd66a944ab123bd7abe1ae4af ]]
bash scripts/build-app.sh </dev/null
title=build/app-ps5/title/PPSA99576
echo 'e6ff45d16adf687855cc3b33b0c8a4132b6504360b221e0a34c7e99fb3ba0036  build/app-ps5/title/PPSA99576/sce_module/libc.prx' | sha256sum -c
test -s "$title/eboot.bin"
test -s "$title/klein-engine.json"
cp -r "$title" /output/
BUILD
docker image rm united-klein
