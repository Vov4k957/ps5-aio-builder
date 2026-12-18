// SPDX-License-Identifier: MIT
#include "ps5lm-block236.h"
#include "ps5lm-policy232.h"
#include <cassert>
#include <condition_variable>
#include <memory>
#include <thread>
#include <immintrin.h>
#include <set>
#include <random>
#include <sys/mman.h>
#define GGML_ASSERT assert
#define GGML_ABORT(...) std::abort()
#define LLAMA_LOG_INFO(...) ((void)0)
#define LLAMA_LOG_WARN(...) ((void)0)
static auto ggml_time_us(){return int64_t(ps5lm13::us());}
static std::string format(const char*,...){return "test";}
struct llama_read_req{uint16_t file;uint64_t offs;size_t size;void *dst;};
struct llama_model{using llama_apr_pf_cb=void(*)(void*,const llama_read_req**,size_t*,const llama_read_req**,size_t*);};
struct File{
    const char*path()const{return "test";}
    size_t size()const{return 1<<24;}
    void read_at(uint64_t off,void*dst,size_t n)const{
        for(size_t i=0;i<n;i++)static_cast<uint8_t*>(dst)[i]=uint8_t((off+i)%251);
    }
};
using llama_files=std::vector<File*>;
#include "native.inc"
static void run_parallel_preads(const llama_files&files,const llama_read_req*r,size_t n){
    for(size_t i=0;i<n;i++)files[r[i].file]->read_at(r[i].offs,r[i].dst,r[i].size);
}
static bool fail_wait=false, fail_submit=false;
static std::set<uint32_t> live;
static unsigned seq=0, waits=0;
extern "C" {
int sceKernelReleaseDirectMemory(int64_t,size_t){return 0;}
int sceAmprCommandBufferReset(ps5_ampr_cb*){return 0;}
int sceAmprAprCommandBufferReadFile(ps5_ampr_cb*,uint64_t*,uint64_t*,uint32_t,void *dst,uint64_t n,uint64_t off){
    File{}.read_at(off,dst,n);return 0;
}
int sceKernelAprSubmitCommandBufferAndGetId(ps5_ampr_cb*,uint32_t,uint32_t *out){
    if(fail_submit)return -1;
    *out=++seq;assert(live.insert(seq).second);return 0;
}
int sceKernelAprWaitCommandBuffer(uint32_t id){
    ++waits;assert(live.erase(id)==1);return fail_wait?-1:0;
}
}
static void apr(){
    File src; llama_files files{&src};
    constexpr size_t page=4096;
    std::vector<unsigned char> pf(4*page*3),sync(2*page*2),dst(page*20,0);
    ps5_apr_engine a;
    a.active=true;a.pipeline=true;a.pf_mem.va=pf.data();a.pf_mem.size=pf.size();
    a.sync_bank_size=2*page;
    a.file_ids={1};a.file_sizes={src.size()};
    for(int b=0;b<4;b++){
        a.pf_banks[b].mem_va=pf.data()+b*page*3;a.pf_banks[b].mem_size=page*3;
        if(b<2)a.sync_va[b]=sync.data()+b*page*2;
    }
    llama_read_req r[14];
    for(size_t j=0;j<14;++j)r[j]={0,j*page+11,page-11,dst.data()+j*page};
    for(int j=0;j<4;++j)a.prefetch_ranges(r+j,1);
    const auto before=waits;
    a.prefetch_ranges(r+4,1);
    if(!block236::opt().old)assert(before==waits);
    a.read_ranges_begin(r,14,files);
    bool denied=false;
    try{a.read_ranges(r,1,files);}catch(const std::logic_error&){denied=true;}
    assert(denied);
    a.read_ranges_finish(files);
    for(auto &v:r)for(size_t i=0;i<v.size;++i)assert(static_cast<uint8_t*>(v.dst)[i]==(v.offs+i)%251);
    for(int k=0;k<2;k++){
        fail_wait=k==0;fail_submit=k==1;
        std::fill(dst.begin(),dst.end(),0);
        a.read_ranges(r+5,9,files);
        for(size_t j=5;j<14;++j)assert(dst[j*page]==(j*page+11)%251);
    }
    fail_submit=fail_wait=false;
    a.prefetch_ranges(r+7,1);a.read_ranges_begin(r+9,5,files);
    a.pf_mem.va=nullptr;
    a.shutdown();assert(live.empty());
}
static void lru(){
    constexpr int L=4,N=16,S=22;
    moe_cache_lru cache;
    cache.init(L,N,S);cache.init236(L,L,1048576);
    int32_t slot[L][N];
    for(int i=0;i<L;i++){std::fill_n(slot[i],N,S);cache.slot_map[i]=slot[i];}
    std::mt19937 rng(42);
    for(int round=0;round<2000;round++){
        if(round%61==0)++block236::active;
        ps5lm22::phase=round%30<10?1:3;
        int l=round%L;
        int n=round%30<10?64:4;
        std::vector<int32_t> ids(n*4);
        for(auto &e:ids)e=rng()%16;
        std::vector<moe_cache_lru::fill> fills,cpu;
        size_t hits=0;
        assert(cache.plan(l,ids.data(),ids.size(),n,4,0,[](size_t){return size_t(0);},fills,cpu,hits));
        cache.publish236(l,85,3);
        std::set<int> unique(ids.begin(),ids.end());
        assert(hits+fills.size()==unique.size());
        for(int e:ids){
            int s=slot[l][e];assert(s>=0&&s<S&&cache.key_of[s]==l*N+e);
            assert(cache.state236[s].projection==7&&!cache.state236[s].pending);
        }
        int total=0,loans=0;
        for(size_t v:cache.resident236)total+=v;
        for(auto &v:cache.state236)loans+=v.loan;
        assert(total==cache.n_filled && loans==cache.loans236 && loans<=S-N);
    }
}
int main(int argc,char **argv){
    using namespace block236;
    assert(argc==2);
    Span r{};assert(align(0,4080,18,8192,4096,r)&&r.lo==0&&r.hi==8192);
    assert(!align(0,UINT64_MAX-20,30,UINT64_MAX,4096,r));
    Plan plan;assert(plan.add(r,8192)&&plan.add({0,4096,8192},8192));
    Span g[2]={{0,8192,12288},{1,0,4096}};
    assert(!plan.group(g,2,12288)&&plan.used==8192&&plan.parts.size()==1);
    assert(plan.group(g,2,16384)&&plan.used==16384);
    Owner o;o.take(1,11);assert(!o.finish(0,11,true));assert(o.finish(1,11,true));
    o.take(2,12);assert(!o.finish(1,11,true));assert(!o.finish(2,12,false));
    Rows table;uint8_t rows[5]={9,7,0,8,0};
    int idx[5]={42,12,12,7,42};
    for(int i=0;i<5;i++)if(table.unique(idx[i],i))rows[i]=uint8_t(idx[i]);
    table.restore(rows,1);
    for(size_t i=0;i<5;++i)assert(rows[i]==idx[i]);
    History h;h.start(23,argv[1]);for(int i=0;i<5;i++)h.note(3,1,true,300);
    h.commit(argv[1]);History q;q.start(23,argv[1]);assert(q.score(3,1)&&!q.score(2,1));
    q.start(24,argv[1]);assert(!q.score(3,1));
    if(auto f=std::fopen(argv[1],"wb"))std::fclose(f);
    q.start(23,argv[1]);assert(!q.score(3,1));std::remove(argv[1]);
    apr();lru();
}
