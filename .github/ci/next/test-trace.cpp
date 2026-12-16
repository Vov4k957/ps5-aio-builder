// SPDX-License-Identifier: MIT
#include "ps5lm-trace.hpp"
#include "json.h"
#include "ggml.h"
#include <cstdlib>
#include <cassert>
#include <iostream>
#include <list>
// Use the server JSON wrapper and its real parser. Only the ggml fatal
// assertion handler is replaced so the host test needs no GPU backend.
extern "C" void ggml_abort(const char *, int, const char *, ...) { std::abort(); }
using json = common_json;
using namespace std::string_view_literals;

struct Tokens {
    int length, prefix;
    bool empty() const { return length==0; }
    size_t size() const { return length; }
    int get_common_prefix(const Tokens &) const { return prefix; }
};
struct Prompt { Tokens tokens; int lora=0; };
struct State {
    Prompt prompt;
    bool disk=true;
    bool disk_is_incremental=false;
    bool has_ram() const { return !disk; }
    bool on_disk() const { return disk; }
};
#include <unordered_set>
static const size_t attempt=0;
static const std::unordered_set<const State *> skip_states;
static void *ctx_dft=nullptr;
enum class incr_load_mode { none, valid };
struct TestPlan { incr_load_mode mode; };
static TestPlan plan_incremental_load(const State &s,int lcp,const Tokens &,void *) { return {lcp<40 ? incr_load_mode::none : incr_load_mode::valid}; }
bool lora_should_clear_cache(int a,int b) { return a!=b; }
#define SRV_TRC(...) ((void)0)
#define SRV_INF(...) ((void)0)

// Build both real selector loops from CI's before and after sources.
static int baseline(Prompt prompt,const Tokens &tokens_new,std::list<State> states) {
    const int lora_new=0;
#include "before.inc"
    return it_best==states.end() ? -1 : (int)std::distance(states.begin(),it_best);
}
static int observe(Prompt prompt,const Tokens &tokens_new,std::list<State> states,std::string *out=nullptr) {
    const int lora_new=0;
#include "after.inc"
    (void)live_prefix;
    if(out) *out=trace.outcome(disk,lcp_best);
    return it_best==states.end() ? -1 : (int)std::distance(states.begin(),it_best);
}
int main() {
    const auto classify=[](const char *payload) {
        const auto body=json::parse(payload);
        const auto original=body.dump();
        std::string result=ps5lm_trace::kind(body);
        assert(body.dump()==original && result.find("private")==std::string::npos);
        return result;
    };
    assert(classify(R"({"messages":[{"role":"user","content":"private"}]})")=="unclassified");
    assert(classify(R"({"messages":[{"role":"user","content":"[SUGGESTION MODE: Suggest what the user might naturally type next.]\nprivate"}]})")=="suggestion_hint");
    assert(classify(R"({"messages":[{"role":"user","content":[{"type":"text","text":" [SUGGESTION MODE: Offer 2 follow-up questions the user is most likely to ask next.]"}]}]})")=="suggestion_hint");
    assert(classify(R"({"messages":[{"role":"system","content":"You are now acting as the managed memory extraction subagent for an AI coding assistant."},{"role":"tool","content":"private"}]})")=="memory_hint");
    assert(classify(R"({"messages":[{"role":"user","content":"Managed memory has TWO directories. Choose which one to write each memory into ..."}]})")=="memory_hint");
    assert(classify(R"({"messages":[{"role":"user","content":"[SUGGESTION MODE: Suggest what the user might naturally type next.]"},{"role":"user","content":"private"}]})")=="unclassified");
    assert(classify(R"({"messages":[{"role":"tool","content":"[SUGGESTION MODE: Suggest what the user might naturally type next.]"}]})")=="unclassified");
    assert(classify(R"({"messages":[null,{"role":"user","content":null}]})")=="unclassified");
    assert(classify("{}")=="unknown");
    assert(classify(R"({"messages":[{"role":"developer","content":[{"text":"  \n "},{"text":false},{"text":"  You are now acting as the managed memory extraction subagent."}]}]})")=="memory_hint");
    assert(classify(R"({"messages":[{"role":"user","content":[{"text":"  "},{"text":"private"},{"text":"[SUGGESTION MODE: Suggest what the user might naturally type next.]"}]}]})")=="unclassified");
    assert(classify(R"({"messages":[{"role":"system","content":"You are now acting as the managed memory extraction subagent."},{"role":"user","content":"  [SUGGESTION MODE: Suggest what the user might naturally type next.]"}]})")=="ambiguous");
    const auto large=std::string(R"({"messages":[{"role":"user","content":")")+std::string(131072,'a')+R"("}]})";
    assert(classify(large.c_str())=="unclassified");
    std::string why;
    const Prompt empty={{0,0}};
    assert(observe(empty,{100,0},{{{{100,24}}}},&why)==-1 && why=="below_25pct");
    assert(observe(empty,{100,0},{{{{100,25}}}},&why)==0 && why=="selected");
    assert(observe(empty,{100,0},{{{{100,0}}}},&why)==-1 && why=="no_common_prefix");
    assert(observe(empty,{100,0},{{{{100,50},1}}},&why)==-1 && why=="lora_mismatch");
    assert(observe(empty,{100,0},{},&why)==-1 && why=="no_ssd_entry");
    int n=0;
    for(bool incr:{false,true}) for(int live:{0,30,90}) for(int first=0;first<=100;++first) for(int second=0;second<=100;++second) {
        Prompt prompt={{100,live}};
        const Tokens query={100,0};
        std::list<State> states={{{{100,first}},true,incr},{{{160,second}},false},{{{100,second},1}}};
        assert(baseline(prompt,query,states)==observe(prompt,query,states));
        ++n;
    }
    std::cout<<"Native request markers OK, unchanged selection in "<<n<<" cache scenarios\n";
}
