// SPDX-License-Identifier: MIT
#include "ps5lm-session.hpp"
#include "ps5lm-ssd.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <ctime>
#include <map>
#include <string>
#include <vector>

using json = nlohmann::json;
struct server_context_meta {
    std::string model_name="test-model", model_ftype="test";
    std::vector<std::string> model_aliases={"test"}, model_tags, model_output_modalities;
    bool has_inp_image=false,has_inp_audio=false,has_inp_video=false,has_mtmd=false;
    int model_vocab_type=0,model_vocab_n_tokens=0,slot_n_ctx=65536,model_n_ctx_train=1048576,
        model_n_embd_inp=0,model_n_params=0,model_size=0;
};
static json server_model_architecture_json(bool,bool,bool,const std::vector<std::string>&) {
    return json::object();
}
#include "models.inc"
#define GGML_ASSERT(cond) assert(cond)
#define GGML_ABORT(...) std::abort()
#include "lru.inc"
#include "pins.inc"

static void models_and_sessions() {
    using namespace ps5lm15;
    server_context_meta meta;
    for (int window:{65536,98304,49152}) {
        meta.slot_n_ctx=window;
        const auto res=get_res_models(meta);
        const auto & model=res.at("data").at(0);
        assert(model.at("id")==meta.model_name && model.at("n_ctx").is_number_integer());
        assert(model.at("n_ctx")==window && model.at("meta").at("n_ctx")==window);
        assert(model.at("meta").at("n_ctx_train")==1048576 && res.contains("models"));
    }
    using Headers=std::map<std::string,std::string>;
    const auto a=session_key(Headers{{"X-PS5LM-Session","test-a"}});
    const auto b=session_key(Headers{{"x-ps5lm-session","test-b"}});
    assert(a && b && a!=b && a==session_key(Headers{{"x-ps5LM-Session","test-a"}}));
    assert(!session_key(Headers{}) && !session_key(Headers{{"X-PS5LM-Session","${session_id}"}}));
    assert(!session_key(Headers{{"X-PS5LM-Session",std::string(129,'x')}}));
    Ledger l;
    l.report(0,0,0,0);
    const auto empty=l.lookup(0).format<json>();
    assert(empty["reuse_pct"].is_null() && empty["status"]=="нет данных");
    l.report(1,a,900,100);
    l.report(2,b,0,90);
    l.report(3,a,0,100);
    const auto row=l.lookup(a).format<json>();
    assert(row["cached"]==900 && row["evaluated"]==200 && row["requests"]==2);
    assert(std::abs(row["reuse_pct"].get<double>()-90000.0/1100.0)<1e-10);
    assert(l.lookup(0).total()==1190 && l.lookup(b).total()==90);
    Ledger other;
    for (U i=1;i<=64;++i) other.record(i,1,1);
    other.record(1,2,2);
    other.record(65,1,1);
    assert(other.lookup(1).cached==3 && !other.lookup(2).total() && other.lookup(65).requests==1);
}

static void planner() {
    using namespace ps5lm15;
    moe_cache_lru lru;
    lru.init(1,6,3);
    std::vector<int32_t> slots(6,lru.empty);
    lru.slot_map[0]=slots.data();
    std::vector<moe_cache_lru::fill> fills,cpu;
    size_t hits=0;
    auto run=[&](std::vector<int32_t> ids, size_t cpu_count=0, bool accepted=true) {
        auto before=Counts::sample();
        auto ok=lru.plan(0,ids.data(),ids.size(),ids.size(),1,1,
            [&](size_t){return cpu_count;},fills,cpu,hits);
        assert(ok==accepted);
        auto d=Counts::sample().since(before);
        assert(d.valid() && d.routes==(ok?ids.size():0) && d.hits==hits);
        return d;
    };
    Request req;
    req.begin(true);
    auto cold=run({0,0,1});
    assert(cold.probes==2 && cold.misses==2 && !cold.route_hits && !cold.evicted);
    auto hot=run({0,0,1,2});
    assert(hot.probes==3 && hot.hits==2 && hot.route_hits==3 && hot.misses==1 && !hot.evicted);
    ++ps5lm13::apr().hit;
    counters().read(123,456);
    auto prefill=Counts::sample().since(req.base);
    assert(prefill.bytes==123 && prefill.elapsed==456 && prefill.pf_hit==1 && prefill.hits==2);
    req.generated(1);
    assert(req.first && req.base.probes==5);
    auto victim=run({2,3});
    assert(victim.evicted==1 && victim.misses==1 && victim.hits==1);
    auto split=run({4,5},1);
    assert(split.misses==2 && split.evicted==1 && cpu.size()==1);
    assert(!run({0,1,2,3},0,false).probes);
    req.generated(1);
    assert(req.base.probes==5);
    req.skipped(1,2048,true);
    req.joined(10); req.joined(2);
    assert(req.wait_max==10 && req.wait_us==12 && req.writer_joins==2);
    req.finish(1,0,false);
    req.begin(true);
    assert(!req.skips && !req.first && !req.wait_us);
    req.cancelled=true;
    req.finish(2,0,true);
}

static void storage() {
    using namespace ps5lm_ssd;
    Writer w;
    auto active=std::make_shared<Ticket>();
    w.active=active;
    assert(w.skip(true,false,false) && !w.skip(false,false,false));
    assert(!w.skip(true,true,false) && !w.skip(true,false,true));
    for (auto state:{1,-1}) { active->state=state; assert(!w.skip(true,false,false)); }
    for (auto n:{0,100,200,300,400,700,800}) assert(!optional_pin15(n,100,700,200,300,400));
    assert(optional_pin15(500,100,700,200,300,400));
    struct H { uint64_t fp,size_tgt,size_dft,size_spec; uint32_t n_tokens,flags; };
    H h{4,70,20,10,1024,7};
    assert(check_header15(h,5,100,100)==SysCheck::foreign);
    assert(check_header15(h,4,100,100)==SysCheck::accept);
    assert(check_header15(h,4,100,99)==SysCheck::oversized);
    assert(check_header15(h,4,99,100)==SysCheck::oversized);
    h.flags=2;
    assert(check_header15(h,4,100,100)==SysCheck::malformed);
    h.flags=7; h.size_tgt=UINT64_MAX;
    assert(check_header15(h,4,0,0)==SysCheck::oversized);
    auto p=std::make_shared<Point>();
    p->data_tgt.assign(2*chunk15+23,42); p->data_dft={1,2}; p->data_spec={3};
    auto hash=UINT64_C(14695981039346656037);
    for (auto buf:{&p->data_tgt,&p->data_dft,&p->data_spec}) hash=checksum(hash,buf->data(),buf->size());
    assert(w.post(*p,"large.chk"));
    w.finish();
    assert(p->ssd11->hash==hash && !w.busy() && w.bytes()==2*chunk15+26);
    auto loaded=w.read<Point>(p);
    assert(loaded && loaded->data_tgt.size()==2*chunk15+23 && loaded->data_tgt.back()==42);
    auto f=std::fopen("large.chk","ab");
    assert(f && std::fputc(1,f)==1 && !std::fclose(f));
    assert(!w.read<Point>(p) && p->ssd11->state==-1);
    p.reset(); assert(!w.bytes());
    Point failed;
    failed.data_tgt={1,2};
    w.post(failed,"missing/cp");
    w.finish();
    assert(failed.ssd11 && failed.ssd11->state==-1 && !w.busy());
}

int main() {
    models_and_sessions();
    planner();
    storage();
    pins();
}
