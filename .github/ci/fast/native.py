"""Adapt only host and download steps after computing the RADV fingerprint.

The original script contains all pins, checks and target commands. Require
each insertion point to match uniquely, including on the legacy FTP path.
"""
from pathlib import Path

script = Path("scripts/test-native-build.sh")
text = script.read_text()


def insert(anchor, before="", after=""):
    global text
    if text.count(anchor) != 1:
        raise ValueError(f"Unexpected native build recipe near {anchor}")
    text = text.replace(anchor, before + anchor + after)


insert('# Host checks, no console or server required.\n', after='''\
ci="$GITHUB_WORKSPACE/.github/ci/fast"
source "$ci/parallel.sh"
downloads="$GITHUB_WORKSPACE/.ci-cache/downloads"
mkdir -p "$downloads"
native_path="$PATH"
source "$ci/host-env.sh"
''')
insert('vk="$PS5LM_NATIVE_SOURCES/PS5_Vulkan"\n', before='''\
if [[ ${PS5LM_COLD:-false} != true ]]; then
    ccache --show-stats
    export PATH="$native_path"
    unset CCACHE_DIR CCACHE_MAXSIZE CCACHE_COMPILERCHECK CCACHE_NODIRECT
fi
''')

vk = 'fetch_pinned https://github.com/mihawk-99/PS5_Vulkan.git "$vk" "$vk_revision"\n'
sdk = 'fetch_pinned https://github.com/mihawk-99/PS5_PayloadSDK.git "$sdk_fork" "$sdk_revision"\n'
insert(vk + sdk, before='fetch_vk() {\n    ', after='}\nps5lm_parallel fetch_vk fetch_sdk\n')
insert(sdk, before='}\nfetch_sdk() {\n    ')

# Check both cached and freshly downloaded data before use. Retain the
# upstream fallback for zlib, and the original OpenGL SDK manifest checks.
insert('if [[ ! -f "$zlib_archive" ]]; then\n', before='''\
if printf '%s  %s\\n' "$zlib_sha" "$downloads/zlib.tar.gz" | sha256sum -c --status 2>/dev/null; then
    mkdir -p "$(dirname "$zlib_archive")"
    cp "$downloads/zlib.tar.gz" "$zlib_archive"
fi
''')
insert('timeout 300 bash "$vk/tools/setup-native-dependencies.sh"\n', after='''\
if printf '%s  %s\\n' "$zlib_sha" "$zlib_archive" | sha256sum -c --status 2>/dev/null; then
    cp "$zlib_archive" "$downloads/zlib.tar.gz"
fi
''')
gl = 'a3ce70a1d3278a2367c3135f034d4925dc85cc4bda30916f44aa474d37241053'
insert('    curl -fL --retry 2 --max-time 300 ', before=f'''\
    if echo "{gl}  $downloads/gl.tar.gz" | sha256sum --check --status 2>/dev/null; then
        cp "$downloads/gl.tar.gz" "$glarchive.part"
    else
    ''')
insert('    echo "' + gl + '  $glarchive.part" | sha256sum --check --status\n',
       before='    fi\n', after='    cp "$glarchive.part" "$downloads/gl.tar.gz"\n')
Path('scripts/test-native-ci.sh').write_text(text)
