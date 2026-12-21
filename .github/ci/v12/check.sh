#!/usr/bin/env bash
# Manual suite only. The title workflow uses prepare.sh directly.
set -euo pipefail
source "$(dirname "$0")/prepare.sh"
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
src=Path(sys.argv[1]).parents[2]/"src"
d=(src/"models/dflash.cpp").read_text()
a=d.index("ggml_tensor * llama_model_dflash::graph_base::build_inp_tokens()")
b=d.index("\n}",a)+2
c=d.index("    ggml_tensor * inpL = streamed_noise_embd",b)
e=d.index("    if (hparams.f_embedding_scale",c)
g=(src/"llama-graph.cpp").read_text()
x=g.index("void llm_graph_input_embd::set_input(")
y=g.index("    if (ubatch->embd_row && embd_rows)",x)
Path(sys.argv[2]).with_name("rows.inc").write_text(d[a:b]+"""
ggml_tensor * llama_model_dflash::graph_base::lookup(ggml_tensor *inp_tokens) {
"""+d[c:e]+"    return inpL;\n}\n"+g[x:y]+"}\n")
PY
source "$ci/../fast/parallel.sh"
check_rows() {
    c++ -std=c++17 -O1 -I"$tmp" "$ci/test-rows.cpp" -o "$tmp/rows"
    "$tmp/rows"
}
check_draft() {
    c++ -std=c++17 -O1 -I"$tmp" "$ci/test-dflash.cpp" -o "$tmp/dflash"
    "$tmp/dflash"
}
check_pairs() {
    c++ -std=c++17 -O1 -pthread -I"$server" -I"$tmp" "$ci/test-pairs.cpp" -o "$tmp/pairs"
    "$tmp/pairs"
}
check_package() {
    c++ -std=c++17 -O1 -I"$app" "$ci/test-package.cpp" "$app/model_plan.cpp" -o "$tmp/package"
    "$tmp/package"
}
check_profile() {
    c++ -std=c++20 -O1 -I"$app" -I"$llama/vendor" "$ci/test-profile.cpp" "$app/settings.cpp" -o "$tmp/profile"
    "$tmp/profile"
}
ps5lm_parallel check_rows check_draft check_pairs check_package check_profile
