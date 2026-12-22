"""Install the V24.3 FW700 variant after the normal V24.3 checks."""
from hashlib import sha256
import json
import os
from pathlib import Path

# The native build verifies Mesa plus patches 0007-0010 first. Make a
# deterministic child for git archive using a private index. Neither the
# pinned checkout nor the verified parent is changed, including on reruns.
patch = Path(__file__).with_name('direct.patch')
digest = sha256(patch.read_bytes()).hexdigest()
hook = r'''
fw700_patch="$GITHUB_WORKSPACE/.github/ci/v243-fw700/direct.patch"
echo "@PATCH_SHA@  $fw700_patch" | sha256sum --check
fw700_commit() (
    set -euo pipefail
    cd "$mesa"
    test "$(git rev-parse HEAD)" = "$mesa_patched"
    stage=$(mktemp -d)
    trap 'rm -rf -- "$stage"' EXIT
    export GIT_INDEX_FILE="$stage/index"
    git read-tree "$mesa_patched"
    git apply --cached --whitespace=error "$fw700_patch"
    src=src/amd/vulkan/winsys/ps5/radv_ps5_platform.c
    test "$(git diff --cached --name-only)" = "$src"
    test "$(git rev-parse ":$src")" = 1cb3ae5b46d4797d9b8c3fd2c5ca4bb49a38c7a9
    export GIT_AUTHOR_DATE='2026-12-22T00:00:00Z' GIT_COMMITTER_DATE='2026-12-22T00:00:00Z'
    export GIT_AUTHOR_NAME='PS5LM CI' GIT_COMMITTER_NAME='PS5LM CI'
    export GIT_AUTHOR_EMAIL='ci@ps5lm.invalid' GIT_COMMITTER_EMAIL='ci@ps5lm.invalid'
    tree=$(git write-tree)
    git commit-tree "$tree" -p "$mesa_patched" -m 'PS5LM V24.3 FW700: suspend in the submitting thread'
)
fw700_revision=$(fw700_commit)
test "$(git -C "$mesa" rev-parse "$fw700_revision^")" = "$mesa_patched"
echo "FW700 direct suspend: $mesa_patched -> $fw700_revision"
mesa_patched=$fw700_revision
'''.replace('@PATCH_SHA@', digest)

# fast-build.sh fingerprints this script, including the patch digest, before
# restoring RADV. The native report records the child revision actually built.
script = Path('scripts/test-native-build.sh')
source = script.read_text()
anchor = 'export PS5_MESA_FORK="$mesa" PS5_MESA_REVISION="$mesa_patched"'
if source.count(anchor) != 1 or 'fw700_commit' in source:
    raise ValueError('Unexpected Mesa build recipe')
script.write_text(source.replace(anchor, hook + anchor))

param = Path('ps5/app/sce_sys/param.json')
data = json.loads(param.read_text())
title = data['localizedParameters']['en-US']
if data['titleId'] != 'PPSA99575' or title['titleName'] != 'PS5LM ' + os.environ['PS5LM_VARIANT']:
    raise ValueError('Unexpected V24.3 title')
title['titleName'] += '-FW700'
param.write_text(json.dumps(data, indent=2) + '\n')
