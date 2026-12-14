#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
app=ps5/app
llama="$PWD/third_party/llama.cpp"
server="$llama/tools/server"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git apply --check "$ci/profile.patch"
git apply "$ci/profile.patch"
cp "$ci/0112-paired.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
grep -Fq 'LLAMA_LAYER_INPUT_ATTN_MIX' "$llama/src/models/qwen4exp.cpp"
grep -Fq 'llama_set_embeddings_layer_inp_for_draft' "$llama/common/speculative.cpp"
grep -Fq 'PS5TRACE pair_save' "$server/server-context.cpp"
python3 - "$server/server-context.cpp" "$tmp/slot12.inc" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
a=s.index('    bool paired12() const')
b=s.index('    void create_checkpoint(',a)
c=s.index('    static constexpr uint32_t SLOT_CKPT_MAGIC',b)
d=s.index('    // returns false to decline the task',c)
Path(sys.argv[2]).write_text(s[a:b]+s[c:d])
sched=Path(sys.argv[1]).with_name("server-slot-sched.cpp").read_text()
a=sched.index("server_prompt_reuse server_prompt::get_reuse(")
b=sched.index("\n}",a)+2
Path(sys.argv[2]).with_name("reuse12.inc").write_text(sched[a:b])
# Exercise the production guard and capture path without loading weights in CI.
ctx=(Path(sys.argv[1]).parents[2]/"src/llama-context.cpp").read_text()
a=ctx.index("bool llama_model_is_qwen4_35b_a3b(")
b=ctx.index("\n}",ctx.index("void llama_set_embeddings_layer_inp_for_draft(",a))+2
Path(sys.argv[2]).with_name("capture12.inc").write_text(ctx[a:b])
a=s.index("constexpr int32_t taps[]")
b=s.index('SRV_INF("PS5TRACE dflash2 taps=',a)
Path(sys.argv[2]).with_name("guard12.inc").write_text(s[a:b])
PY
c++ -std=c++17 -O1 -I"$tmp" "$ci/test-dflash.cpp" -o "$tmp/dflash"
"$tmp/dflash"
c++ -std=c++17 -O1 -pthread -I"$server" -I"$tmp" "$ci/test-pairs.cpp" -o "$tmp/pairs"
"$tmp/pairs"
c++ -std=c++17 -O1 -I"$app" "$ci/test-package.cpp" "$app/model_plan.cpp" -o "$tmp/package"
"$tmp/package"
c++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/test-profile.cpp" "$app/settings.cpp" -o "$tmp/profile"
"$tmp/profile"
