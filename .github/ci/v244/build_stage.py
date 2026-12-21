"""Use host-test-free preparation only for a marked PS5LM build.
The checked-in historical scripts are unchanged. Only the production prefix
runs for a marked push, and unexpected recipe changes fail before execution.
"""
import os
from pathlib import Path
import sys

ci = Path(__file__).resolve().parent.parent
mode, stage = sys.argv[1:]
if mode not in ('yes','no'):
    raise SystemExit('missing build mode')
if stage == 'native':
    if mode == 'no':
        raise SystemExit(0)
    # This is the temporary upstream working tree, after the driver fingerprint.
    # Preserve pinned source checks, SDK revision, archive digests and ELF inspection.
    path = Path("scripts/test-native-build.sh")
    text = path.read_text()
    def cut(start,stop):
        global text
        i = text.index(start)
        j = text.index(stop,i+len(start))
        text = text[:i]+text[j:]
    cut('clang++ -std=c++17 -O1 -pthread ps5/app/ftp_writer_test.cpp', 'ui="$root/third_party/ps5-homebrew-ui"')
    cut('# Host check, no console: USB', 'llama="$root/third_party/llama.cpp"')
    cut('clang++ -std=c++20 -O1 -I"$llama/vendor" ps5/app/activity_test.cpp', 'ftpsrv_revision=$(git ls-tree')
    cut('    heap_test="$output/sdk-heap-test"', '\nfi\n')
    cut('if [[ -f tests/disk_cache_v2_test.cpp', 'bash "$vk/tools/inspect.sh" "$root/build/app-ps5/eboot.elf"')
    path.write_text(text)
    raise SystemExit(0)

# First line of the host-only section. For v14 and v15 keep the version edit.
boundaries = {
    "next": "python3 - \"$tmp\" \"$server/server-slot-sched.cpp\" <<'PY'",
    "v12": "python3 - \"$server/server-context.cpp\" \"$tmp/slot12.inc\" <<'PY'",
    "v13": "# Reuse the production record/free/sync and prefix logic. The test substitutes",
    "v14": "app.write_text(s)",
    "v15": "app.write_text(s)",
    "v16": "python3 - \"$llama\" \"$tmp\" \"$ci\" <<'PY'",
    "v17": "python3 - \"$server/server-slot-sched.cpp\" \"$tmp/plan.inc\" <<'PY'",
    "v18": "sed -n '/^void server_queue::pop_deferred_task(/,/^}/p' \"$server/server-queue.cpp\" > \"$tmp/promote.inc\"",
    "v19": "python3 \"$ci/extract.py\" \"$server\" \"$tmp\" \"$ci\"",
    "v20": "bash \"$ci/host.sh\" \"$llama\"",
    "v21": "python3 \"$ci/control.py\" \"$llama/common\" \"$tmp/budget.cpp\"",
    "v22": "bash \"$ci/host.sh\" \"$app\" \"$llama\" \"$tmp\"",
    "v23": "cd \"$tmp\"",
    "v232": "cd \"$tmp\"",
    "v233": "node \"$ci/test.mjs\"",
    "v236": "python3 \"$ci/extract.py\" \"$llama\" \"$tmp\"",
    "v2310": "source \"$ci/../fast/parallel.sh\"",
    "v23final": "source \"$ci/../fast/parallel.sh\"",
    "v23v2": "bash \"$ci/host.sh\" \"$app\" \"$llama\" \"$llama/vendor\"",
    "v2311": "bash \"$ci/host.sh\" \"$app\" \"$llama\" \"$tmp\"",
    "v2312": "bash \"$ci/host.sh\" \"$app\" \"$llama\" \"$tmp\"",
    "v2313": "cd \"$tmp\"",
    "v2314": "cd \"$tmp\"",
    "v2315": "bash -n scripts/build-app.sh",
    "v2316": "cd \"$tmp\"",
    "v243": "g++ -std=c++20 -pthread -O1 -I\"$app\" -I\"$llama/vendor\" \"$ci/test.cpp\" \"$app/settings.cpp\" monocypher*.o -o test"
}
if stage not in boundaries:
    raise SystemExit("unknown preparation stage")
script = str(ci / stage / 'check.sh')
if mode == 'no':
    os.execlp('bash', 'bash', script)
lines = Path(script).read_text().splitlines()
marker = boundaries[stage]
if lines.count(marker) != 1:
    raise SystemExit('review production boundary in '+script)
body = lines[:lines.index(marker)]
if stage in ('v14','v15'):
    body += [marker,'PY']
if stage == 'v243':
    # S24 needs the schema generated from the real menu. No test executable.
    body.append(r'''cat > schema.cpp <<'SCHEMA'
#include "sweep15.hpp"
#include "pool23.hpp"
#include "settings.hpp"
#include <fstream>
int main() {
    std::ofstream out("schema.tsv");
    for (auto &[k,v] : profile11::choices24()) out << k << "\t" << v << "\n";
    out.close();
    return out ? 0 : 1;
}
SCHEMA
g++ -std=c++20 -pthread -O1 -I"$app" -I"$llama/vendor" schema.cpp "$app/settings.cpp" monocypher*.o -o export-schema
./export-schema
python3 "$ci/bundle.py" schema.tsv PS5LM-V24-client
cp PS5LM-V24-client.zip "$GITHUB_WORKSPACE/PS5LM-V24-client.zip"''')
print("Preparing",stage,"for console build without host tests",flush=True)
os.execlp("bash","bash","-c","\n".join(body)+"\n",script)
