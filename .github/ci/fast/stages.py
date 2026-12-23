"""Add a save point after the verified driver without exporting shell state."""
from pathlib import Path
import re


path = Path("scripts/test-native-ci.sh")
text = path.read_text()


def mark(anchor, before="", after=""):
    global text
    if text.count(anchor) != 1:
        raise ValueError(f"Unexpected native recipe near {anchor}")
    text = text.replace(anchor, before + anchor + after)


# Fetch the same pinned Mesa commit alongside Vulkan and the SDK, inside
# the isolated build container. Keep the original Mesa checks and fallback.
base, = re.findall(r"^mesa_base=([0-9a-f]{40})$", text, re.M)
url, = re.findall(r"fetch --depth 1 (https://github\.com/mihawk-99/PS5_Mesa\.git) ", text)
parallel = "ps5lm_parallel fetch_vk fetch_sdk\n"
mark(parallel, before=f'''\
fetch_mesa() {{
    fetch_pinned {url} "$PS5LM_NATIVE_SOURCES/PS5_Mesa" {base}
}}
if [[ $1 == driver ]]; then
    ps5lm_parallel fetch_vk fetch_sdk fetch_mesa
else
''', after="fi\n")

# Both invocations start in clean shells. Re-run pin and working tree checks,
# reconstruct paths and exports from the recipe and never source a saved env.
mark('zlib_archive="$vk/.deps/native/zlib/zlib-1.3.2.tar.gz"\n',
     before='if [[ $1 == driver ]]; then\n')
mark('export PS5_VULKAN_ROOT="$vk"\n', before='else\n    export PS5_PAYLOAD_SDK_FORK="$sdk_fork"\nfi\n')
mark('timeout 180 make -C "$vk" libc\n',
     before='if [[ $1 == driver ]]; then\n', after='fi\n')
mark('run_with_timeout 1800 bash "$GITHUB_WORKSPACE/.github/ci/fast-build.sh" radv "$vk" "$mesa_patched"\n',
     before='''\
radv_manifest() (
    cd "$1" || exit 1
    [[ -f files.sha256 && ! -L files.sha256 && -d include && -d lib && -f PROVENANCE.txt ]] || exit 1
    # Reject links, devices and unlisted files before consuming a restored
    # driver. Never interpret paths from a partially validated manifest.
    [[ -z $(find . ! -type f ! -type d -print -quit) ]] || exit 1
    find . -type f ! -path ./files.sha256 -printf '%P\\0' | LC_ALL=C sort -z |
        xargs -0 sha256sum | cmp -s - files.sha256
)
saved="$GITHUB_WORKSPACE/.ci-cache/radv"
if [[ $1 == driver ]]; then
    if [[ -e "$saved" ]]; then
        [[ -d "$saved" && ! -L "$saved" ]]
        if ! radv_manifest "$saved"; then
            echo "Discarding inconsistent RADV cache"
            rm -f -- "$saved/files.sha256"
        fi
    fi
''', after='''\
    # fast-build.sh checked the SDK, Mesa revision and library digest.
    radv_manifest "$saved"
    echo "Verified RADV cache for $mesa_patched"
    exit 0
fi
# Check the actual inputs of the linker again across the step boundary.
radv="$vk/.deps/native/radv-release"
[[ "$(cat "$PS5_PAYLOAD_SDK/.ps5-sdk-revision")" == "$sdk_revision" ]]
(cd "$radv" && sha256sum --check --status "$GITHUB_WORKSPACE/.ci-cache/radv/files.sha256")
''')
path.write_text(text)
