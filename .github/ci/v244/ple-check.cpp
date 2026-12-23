// Header emitted by the real patch. Run in the existing Actions preparation
// step; no network, weights, PS5, or special device headers are needed.
#include "ps5lm-ple244.hpp"
#include <cassert>

// Use the emitted Rows and the exact gather body. A delayed fake reader
// makes a premature cache publication observable without a device or GGUF.
#include <unordered_map>
#include <stdexcept>
#define GGML_ASSERT(x) assert(x)
#define GGML_ABORT(...) throw std::runtime_error("read failed")
namespace block236 {
    struct Flags {bool rows=true, ways=false;};
    struct Stats {size_t collisions=0, avoided=0, copyB=0;};
    Flags &opt(){static Flags v; return v;}
    Stats &stats(){static Stats v; return v;}
    #include "ple-scatter.inc"
}
namespace ps5lm13 { uint64_t us(){static uint64_t t=0;return ++t;} }
namespace ps5lm22 {
    int phase=1;
    int index(){return phase;}
    bool is(const char *,const char *v){return std::strcmp(v,"keep-mask")==0;}
}
namespace ps5lm23 { uint64_t epoch(){return 1;} }
namespace b2310 {
    struct Work {struct {bool on=true; ple244::Counts ple[5]{};} obs;} work;
    bool active(){return true;}
}

namespace fixture {
constexpr size_t row_size=ple244::swift_width;
constexpr uint64_t offs=32;
constexpr uint16_t file=1;
struct Request {uint16_t part; uint64_t pos; size_t len; uint8_t *dst;};
uint8_t byte(size_t k,size_t j){return uint8_t(k*13+(k>>16)+j);}
struct Model {
    ple244::Cache ple_cache244;
    std::vector<Request> pending;
    int submitted=0, finished=0;
    bool fail=false;
    void read_ranges(const Request *q,size_t n) {
        if(fail)throw std::runtime_error("fixture");
        for(size_t i=0;i<n;++i) {
            assert(q[i].part==file && q[i].len==row_size && q[i].pos>=offs);
            assert((q[i].pos-offs)%row_size==0);
            const size_t k=(q[i].pos-offs)/row_size;
            for(size_t j=0;j<row_size;++j)q[i].dst[j]=byte(k,j);
        }
    }
    void read_ranges_begin(const Request *q,size_t n){
        assert(pending.empty() && n);
        pending.assign(q,q+n);++submitted;
    }
    void read_ranges_finish(){
        assert(!pending.empty());
        auto q=std::move(pending);pending.clear();++finished;
        read_ranges(q.data(),q.size());
    }
} model;
struct Batch {bool token=true; int n_seqs=1; bool is_mixed()const{return false;}};
struct Hybrid {
    int calls=0;
    bool fail=false;
    bool expect_pending=false;
    void set_input(const Batch *){
        ++calls;
        assert(expect_pending==!model.pending.empty());
        if(fail)throw std::runtime_error("fixture");
    }
} hybrid;
size_t ggml_nbytes(size_t size){return size;}
void run(std::vector<int32_t> idx,bool split){
    const auto input=idx;
    static const struct Table { int64_t ne[2]={128,int64_t(ple244::swift_rows)}; } table;
    const auto *ple=&table;
    const Batch b;
    const auto *ubatch=&b;
    auto *hybrid244=&hybrid;
    hybrid.expect_pending=split;
    const auto table_rows=idx.size()*row_size;
    std::vector<uint8_t> table_data;
    std::vector<Request> table_reqs;
    std::vector<ple244::Miss> misses244;
    const int before=hybrid.calls;
    {
        #include "ple-rows.inc"
    }
    assert(model.pending.empty() && hybrid.calls==before+1);
    for(size_t i=0;i<input.size();++i) {
        assert(idx[i]==int32_t(i));
        for(size_t j=0;j<row_size;++j)assert(table_data[i*row_size+j]==byte(input[i],j));
    }
}
void check(){
    run({0,55,56,56,57},true);
    run({56,0,0,56},false);
    run({56,100,100,55,101},true);
    const auto &s=b2310::work.obs.ple[1];
    assert(s.batches==3 && s.rows==14 && s.hits==6 && s.loads==6 && s.dedup==2 && s.paired==2);
    ps5lm22::phase=3;
    run({55,102,102},false);
    ps5lm22::phase=1;
    for(int failure=0;failure<2;++failure){
        const int32_t key=110+failure;
        model.fail=failure==0; hybrid.fail=failure==1;
        bool caught=false;
        try {run({key,56,key},true);}catch(const std::runtime_error &){caught=true;}
        assert(caught && model.pending.empty() && model.finished==model.submitted);
        auto &c=model.ple_cache244;
        assert(c.keys[c.locate(key,false)]!=key);
        model.fail=hybrid.fail=false;
        run({key,56,key},true);
    }
}
} // namespace fixture

int main() {
    fixture::check();
    using namespace ple244;
    Cache c;
    int tensor=0;
    const auto reset = [&](Policy p, uint64_t off=32) {
        c.ensure(&tensor, swift_width, 1, off, p);
    };
    const auto put = [&](int32_t k, uint8_t value) {
        const auto i=c.locate(k,true);
        assert(i<slots);
        std::memset(c.data.data()+i*swift_width,value,swift_width);
        c.keys[i]=k;
    };
    const auto get = [&](int32_t k) {
        const auto i=c.locate(k,false);
        assert(i<slots);
        if(c.keys[i]!=k)return -1;
        const auto *p=c.data.data()+i*swift_width;
        for(size_t j=1;j<swift_width;++j)assert(p[j]==p[0]);
        return int(p[0]);
    };

    const int32_t a=37, b=a+int32_t(slots);
    reset(Policy::direct);
    put(a,10); put(b,11);
    assert(get(a)<0 && get(b)==11);
    reset(Policy::two);
    put(a,10); put(b,11);
    assert(get(a)==10 && get(b)==11);

    reset(Policy::keep);
    assert(c.state.size()==65536);
    int32_t k[6]{};
    unsigned n=0;
    for(int32_t key=0; key<int32_t(swift_rows) && n<6; ++key)
        if((mix(uint32_t(key)) & (slots/ways-1))==0)k[n++]=key;
    assert(n==6);
    for(int j=0;j<4;++j)put(k[j],uint8_t(100+j));
    assert(get(k[0])==100);
    const auto before=c.state[0];
    assert(get(k[4])<0 && get(k[5])<0 && c.state[0]==before);
    put(k[4],104);
    assert(get(k[0])==100 && get(k[1])<0 && get(k[4])==104);
    assert(get(k[2])==102 && get(k[3])==103);
    put(k[5],105); // all four had a second chance
    assert(get(k[5])==105);
    reset(Policy::keep);
    assert(get(k[5])==105);
    reset(Policy::keep,64);
    assert(get(k[5])<0);

    Counts stats;
    auto &h=c.history;
    h.start(1);
    // Offset 32. Row 56 starts at byte 4064. Rows 55 and 57 share its pages.
    std::vector<Miss> group={{0,55},{1,56},{2,57}};
    h.observe(group,32,stats);
    assert(stats.pages==2 && !stats.revisit && stats.crossing==1);
    h.tag(56,true,stats);
    h.start(1);
    h.observe(group,32,stats);
    assert(stats.reread==1 && stats.pages==4 && stats.revisit==2);
    h.start(2);
    Counts fresh;
    h.observe(group,32,fresh);
    assert(!fresh.reread && !fresh.revisit);
    h.observe({{0,int32_t(swift_rows-1)}},page-1,fresh);
    assert(fresh.pages>=3);
}
