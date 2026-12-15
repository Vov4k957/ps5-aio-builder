#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
ui="$PWD/third_party/ps5-homebrew-ui"
git -C "$ui" apply --check "$ci/ui.patch"
git -C "$ui" apply "$ci/ui.patch"
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
grep -Fq 'kPages = 2;' ps5/app/dashboard.hpp
grep -Fq 'kSettingsPage = 1;' ps5/app/dashboard.hpp
grep -Fq '{ "Home", "Settings" }' ps5/app/dashboard.cpp
grep -Fq 'case kHomePage: draw_home(scene)' ps5/app/dashboard.cpp
grep -Fq 'draw_settings(scene)' ps5/app/dashboard.cpp
grep -Fq 'push(live_.gen_history, live_.gen_tps)' ps5/app/stats.cpp
! grep -Eq 'push\(live_\.(temp|power|cpu|gpu)_history' ps5/app/stats.cpp || exit 1
cp "$ci/0114-v13.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch

# Reuse the production record/free/sync and prefix logic. The test substitutes
# a deterministic device and disk-independent model stubs for the PS5 runtime.
python3 - "$llama" "$tmp" <<'PY'
from pathlib import Path
import sys
root, tmp = map(Path, sys.argv[1:])
vk = (root/'ggml/src/ggml-vulkan/ggml-vulkan.cpp').read_text()
def extract(name):
    start = vk.index('static void ggml_backend_vk_' + name + '(')
    return vk[start:vk.index('\n}',start)+2]
(tmp/'vk.inc').write_text('\n'.join(map(extract, ('event_record','device_event_free','device_event_synchronize')))+'\n')
server = (root/'tools/server/server-context.cpp').read_text()
i = server.index('    void recovery13(')
(tmp/'recovery.inc').write_text(server[i:server.index('    bool disk_points11()',i)])
PY
g++ -std=c++17 -pthread -I"$ui/src" "$ui/src/gfx/font.cpp" -I"$llama/vendor" -I"$tmp" -I"$llama/ggml/include" -I"$llama/tools/server" "$ci/test.cpp" -o "$tmp/host-test"
(cd "$tmp" && ./host-test 2>sample.log) || { cat "$tmp/sample.log" >&2; exit 1; }
grep -Fq 'verified=0 reason=checksum' "$tmp/sample.log"
grep -Fq 'pos=5/6,4/5,3/5,3/4,3/3,2/2,1/2' "$tmp/sample.log"
grep -Fq 'resident=1 batch_limit=1 no_table=1' "$tmp/sample.log"
grep -Fq 'read_peak_B=' "$tmp/sample.log"
grep -Fq 'sync_bank_peak_B=' "$tmp/sample.log"
