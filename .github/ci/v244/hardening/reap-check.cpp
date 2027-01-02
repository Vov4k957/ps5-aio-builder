// SPDX-License-Identifier: MIT
// Host-only stand. Compile separately against the generated v68 tree.
#include "ggml-impl.h"
#include "ps5lm-v23.h"
#include "ps5lm-reap-backend.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <fstream>
#include <iterator>
#ifdef NDEBUG
#error Assertions required
#endif

static int syncs=0, reads=0, steps=0;
extern "C" {
void ggml_abort(const char *,int,const char *,...){std::abort();}
bool ggml_is_contiguous(const ggml_tensor *){return true;}
void ggml_backend_tensor_get(const ggml_tensor *t,void *dst,size_t offset,size_t bytes){
    assert(syncs>0 && offset+bytes<=size_t(t->ne[0]*t->ne[1]*t->ne[2])*4);
    ++reads;std::memcpy(dst,static_cast<const char *>(t->data)+offset,bytes);
}
ggml_cgraph ggml_graph_view(ggml_cgraph *g,int a,int b){
    assert(a<b && b<=g->n_nodes);
    ggml_cgraph v{};v.nodes=g->nodes+a;v.n_nodes=b-a;return v;
}
ggml_status ggml_backend_graph_compute_async(ggml_backend_t,ggml_cgraph *g){
    for(int i=0;i<g->n_nodes;i++){
        auto *t=g->nodes[i];
        if(t->op==GGML_OP_MUL){
            auto *rhs=static_cast<float *>(t->src[1]->data);
            for(int j=0;j<8;j++)static_cast<float *>(t->data)[j]=static_cast<float *>(t->src[0]->data)[j]*rhs[j/2];
        }else{
            assert(t->op==GGML_OP_ADD);
            std::memset(t->data,0,8*sizeof(float)); // model reduction may recycle the storage
        }
        ++steps;
    }
    return GGML_STATUS_SUCCESS;
}
void ggml_backend_synchronize(ggml_backend_t){++syncs;}
}
static std::string data(const char *name){
    std::ifstream in(name,std::ios::binary);
    return {std::istreambuf_iterator<char>(in),{}};
}
int main(){
    using namespace reap1;
    using J=nlohmann::json;
    const auto a=label(J::parse(R"({"ps5lm_class_id":1,"metadata":{"ps5lm_class_id":2}})"));
    assert(a.id==1 && a.source==1);
    const auto b=label(J::parse(R"({"metadata":{"ps5lm_class_id":4}})"));
    assert(b.id==4 && b.source==2);
    assert(!label(J::parse(R"({"ps5lm_class_id":"code","prompt":"code"})")).source);
    assert(!label(J::parse(R"({"metadata":{"ps5lm_class_id":5}})")).id);
    ps5lm22::role=2;ps5lm22::fingerprint=123;ps5lm22::phase=2;
    ps5lm23::request.task=71;ps5lm23::request.single=true;ps5lm23::request.epoch=9;
    ps5lm23::current=&ps5lm23::request.bins[1][1];
    begin(71,9,true,a);
    struct Fill {int expert;};
    const int32_t ids[]={5,3,97,11};
    std::vector<Fill> miss{{11}};
    float v[]={0,0,0,0,6,8,-2,-8.0f/3},gates[]={0,0,.25f,.75f},w[8]{};
    ggml_tensor expert{},gate{},mul{},sum{};
    expert.data=v;gate.data=gates;mul.data=sum.data=w;
    gate.type=mul.type=GGML_TYPE_F32;
    for(int j=0;j<4;j++)gate.ne[j]=mul.ne[j]=j==3?1:2;
    gate.ne[0]=1;mul.op=GGML_OP_MUL;mul.src[0]=&expert;mul.src[1]=&gate;
    sum.op=GGML_OP_ADD;
    ggml_tensor *nodes[]={&mul,&sum};
    ggml_cgraph graph{};graph.n_nodes=2;graph.nodes=nodes;
    if(!ps5lm22::collect()){
        assert(!reap1::enabled() && req.task<0);
        std::snprintf(mul.name,sizeof mul.name,"ffn_moe_weighted-7");
        plan(9,71,2,7,2,2,ids,4,miss,true);
        assert(!req.sample.left && !cut(&graph,-1).end);
        // Even a synthetic armed sample cannot enter the synchronous branch.
        req.sample.left=3;req.sample.layer=7;req.sample.phase=2;
        req.task=71;req.epoch=9;
        assert(!cut(&graph,-1).end);
        assert(!syncs && !reads && !steps && req.bins.empty());
        std::puts("PASS REAP disabled outside sample");
        return 0;
    }
    assert(req.task==71 && req.epoch==9 && req.role==2 && req.fp==123);
    const auto select=[&]{
        req.clock[1][7].until=1;
        plan(9,71,2,7,2,2,ids,4,miss,true);
        assert(req.sample.ids[0]==97 && req.sample.ids[1]==11 && req.sample.miss==2);
    };
    const auto submit=[&](const char *name,unsigned mask){
        std::snprintf(mul.name,sizeof mul.name,"%s",name);
        auto c=cut(&graph,-1);assert(c.ranks==mask);
        if(mask)assert(run(nullptr,&graph,c)==GGML_STATUS_SUCCESS);
    };
    select();submit("ffn_moe_weighted-7",3);submit("ffn_moe_weighted-7",0);
    select();submit("reap1_hit-7",1);submit("reap1_miss-7",2);
    select();submit("reap1_all-7",3);
    assert(syncs==4 && reads==10 && steps==8 && req.bins.size()==2 && !req.dropped);
    auto first=req.bins.at({2,7,97}),second=req.bins.at({2,7,11});
    assert(first.n==3 && first.gate==.75 && first.norm==7.5);
    assert(second.n==3 && second.gate==2.25 && second.norm==7.5);
    // Equal and opposite weighted vectors sum to zero. Each norm is still 2.5.
    req.stamp=42;
    const char *file="stand.tsv";
    Writer out;out.open(file,42);assert(out.emit(req,true,false));std::fclose(out.file);
    const std::string expected="PS5LMREAP1\t42\nT\t71\t123\t9\t2\t0\t"+std::to_string(req.stamp)+
        "\t1\t1\nA\t71\t9\t2\t7\t11\t3\t2.25\t7.5\nA\t71\t9\t2\t7\t97\t3\t0.75\t7.5\nZ\t71\t9\t2\t1\t0\n";
    assert(data(file)==expected);
    Writer next;next.open(file,43);assert(next.emit(req,false,false));std::fclose(next.file);
    assert(data("stand.tsv.previous")==expected && data(file).ends_with("Z\t71\t9\t2\t0\t0\n"));
#ifdef REAP_LOCAL_TSV
    for(int phase:{1,3,4}){
        ps5lm22::phase=phase;
        ps5lm23::current=&ps5lm23::request.bins[phase-1][1];
        req.clock[phase-1][7].until=1;
        plan(9,71,phase,7,2,2,ids,4,miss,true);
        submit("ffn_moe_weighted-7",3);
    }
    assert(req.bins.size()==8);
    ps5lm23::end(71,false);
    const auto native=data("native.tsv"), side=data("expert.tsv");
    const std::string tag="T\t71\t123\t2\t1\t";
    const auto off=native.find(tag);
    assert(off!=std::string::npos);
    const auto pos=off+tag.size();
    const auto stamp=native.substr(pos,native.find('\n',pos)-pos);
    assert(std::stoull(stamp)>0);
    assert(side.find("T\t71\t123\t9\t2\t1\t"+stamp+"\t1\t1\n")!=std::string::npos);
    assert(side.ends_with("Z\t71\t9\t8\t1\t0\n"));
    for(int p=1;p<=4;p++)assert(side.find("A\t71\t9\t"+std::to_string(p)+"\t7\t")!=std::string::npos);
    for(bool cancelled:{true,false}){
        ps5lm23::begin(72,true);
        const auto epoch=ps5lm23::epoch();
        begin(72,epoch,true,b);
        req.bins[{1,7,97}].n=1;
        req.sample.left=1;
        finish(72,epoch+1,false,0); // stale close must not reset this epoch
        assert(req.task==72 && !req.bins.empty());
        ps5lm23::request.bad=!cancelled;
        ps5lm23::end(72,cancelled);
        assert(req.task<0 && req.bins.empty() && !req.sample.left);
        assert(data("expert.tsv")==side && data("native.tsv")==native);
    }
    std::puts("PASS common stamp, phases 1..4, cancellation and ineligible close");
#endif
    begin(72,10,true,b);
    assert(req.bins.empty());
    const auto positions=[&](const std::vector<int> &batch,int first){
        std::vector<int> selected;
        std::vector<int32_t> routes(2*max_rows);
        req.clock[1][7].until=unsigned(first);
        const auto other_layer=req.clock[1][8].until, other_phase=req.clock[3][7].until;
        for(int i=0,base=0;base<8192;i++){
            const int width=batch[i%batch.size()];
            const int n=width<8192-base?width:8192-base;
            for(int j=0;j<n;j++){
                routes[2*j]=(base+j)%128;
                routes[2*j+1]=128+(base+j)%128;
            }
            plan(10,72,2,7,n,2,routes.data(),size_t(2*n),miss,true);
            auto &p=req.sample;
            if(p.left){
                assert(p.row>=0 && p.row<n && p.left==3);
                selected.push_back(base+p.row);
                assert(p.ids[0]==selected.back()%128 && p.ids[1]==128+selected.back()%128);
                p.left=0;
            }
            base+=n;
        }
        assert(req.clock[1][8].until==other_layer && req.clock[3][7].until==other_phase);
        return selected;
    };
    for(int first:{0,1,255,256,int(reap1::stride)-1}){
        std::vector<int> expected_rows;
        for(int i=first;i<8192;i+=int(reap1::stride))expected_rows.push_back(i);
        assert(positions({1},first)==expected_rows);
        assert(positions({16},first)==expected_rows);
        assert(positions({256},first)==expected_rows);
        assert(positions({1,256,73,8},first)==expected_rows);
    }
    assert(!req.dropped);
    std::puts("PASS sample arithmetic, rotation and token partition invariance");
}
