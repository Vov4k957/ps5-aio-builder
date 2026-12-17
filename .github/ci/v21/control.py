"""Exercise the pinned native state machine and token trie without loading a model."""
import sys
from pathlib import Path

common, output = map(Path, sys.argv[1:])
src = (common / "reasoning-budget.cpp").read_text()
hdr = (common / "reasoning-budget.h").read_text()
enum = hdr[hdr.index("enum common_reasoning_budget_state"):].split("};", 1)[0] + "};"
kernel = src[src.index("struct token_matcher {"):src.index("static void common_reasoning_budget_reset(")]
force = src[src.index("bool common_reasoning_budget_force("):].split("\n}", 1)[0] + "\n}"
# Only the model and logging interfaces are stubs. The matcher uses actual token IDs.
output.write_text(r'''
#include "trie.h"
#include <cassert>
#include <climits>
#include <algorithm>
#include <cmath>
#include <string>
#define COM_TRC(...) ((void)0)
using llama_token = int32_t;
using llama_tokens = std::vector<llama_token>;
struct llama_vocab {};
struct llama_sampler { void *ctx; };
struct entry { int id; float logit; };
struct llama_token_data_array { entry *data; size_t size; };
static std::string common_token_to_piece(const llama_vocab *, int, bool) { std::abort(); }
bool common_utf8_is_complete(const std::string &) { std::abort(); }
''' + enum + "\n" + kernel + force + r'''
int main() {
    common_reasoning_budget_ctx ctx{nullptr,
        token_matcher({llama_tokens{1}}), token_matcher({llama_tokens{2,3}}),
        {2,3}, INT_MAX, INT_MAX, REASONING_BUDGET_IDLE, 0, -1};
    llama_sampler sampler{&ctx};
    auto accept = [&](int id) { common_reasoning_budget_accept(&sampler,id); };
    auto fail = [&]() { assert(!common_reasoning_budget_force(&sampler)); };
    assert(!common_reasoning_budget_force(nullptr));
    fail();
    accept(1);
    for (int i=0;i<32000;++i) accept(4);
    assert(ctx.state == REASONING_BUDGET_COUNTING);
    assert(common_reasoning_budget_force(&sampler));
    fail();
    for (int token : {2,3}) {
        entry candidates[]={{2,0.f},{3,0.f},{4,5.f}};
        llama_token_data_array a{candidates,3};
        common_reasoning_budget_apply(&sampler,&a);
        for (auto v:candidates) assert(std::isfinite(v.logit)==(v.id==token));
        accept(token);
    }
    assert(ctx.state==REASONING_BUDGET_DONE);
    fail();
    entry text[]={{4,5.f}};
    llama_token_data_array a{text,1};
    common_reasoning_budget_apply(&sampler,&a);
    assert(text[0].logit==5.f);
    accept(1);accept(2);accept(3);
    assert(ctx.state==REASONING_BUDGET_DONE);
    fail();
}
''')
