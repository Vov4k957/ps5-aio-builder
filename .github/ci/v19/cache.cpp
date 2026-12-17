// Exercise the production lookup, stream readers, checksums and paired retry
// with tiny host stand-ins for the model, token container and GPU state.
#include "server-disk-io.h"
#include "ps5lm-v18.hpp"
#include "ps5lm-v19.hpp"
#include "ps5lm-trace.hpp"
#include <cassert>
#include <cinttypes>
#include <iostream>
#include <cmath>
#include <unordered_set>
#include <fstream>
#define SRV_INF(...)
#define SRV_TRC(...)
#define SRV_DBG(...)
#define SRV_WRN(...)
#define GGML_ASSERT assert
using llama_pos=int;
using llama_token=int;
using common_adapter_lora_info=int;
using common_state_data=std::vector<uint8_t>;
enum {LLAMA_DFLASH_VARIANT_DFLASH2, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY, LLAMA_STATE_SEQ_FLAGS_NONE};
struct llama_context {
    bool draft=false;
    int lo=-1,hi=-1,loads=0;
    bool empty=false,short_read=false,short_swa=false;
    void load(int n) {++loads; hi=empty?-1:n-1; lo=empty?-1:draft?std::max(0,n-2047)+int(short_swa):hi;}
};
llama_context *llama_get_memory(llama_context *p){return p;}
llama_context *llama_get_model(llama_context *p){return p;}
int llama_model_n_swa(llama_context*){return 2048;}
int llama_model_dflash_variant(llama_context*){return LLAMA_DFLASH_VARIANT_DFLASH2;}
bool llama_state_seq_park_is_compact(llama_context*){return true;}
int llama_memory_seq_pos_min(llama_context *p,int){return p->lo;}
int llama_memory_seq_pos_max(llama_context *p,int){return p->hi;}
bool llama_memory_seq_rm(llama_context *p,int,int,int){p->lo=p->hi=-1;return true;}
size_t llama_state_seq_set_data_ext(llama_context*p,const uint8_t *d,size_t size,int,int){
    int n=0;assert(size==sizeof(n)); memcpy(&n,d,size);p->load(n);return size-p->short_read;
}
template<class F>size_t llama_state_seq_load_stream(llama_context*p,int,int*,size_t,size_t*,F cb,void *ud){
    int n=0;if(!cb(&n,sizeof(n),ud))return 0;p->load(n);return sizeof(n)-p->short_read;
}
struct server_tokens:std::vector<int>{
    using vector::vector;
    bool has_media()const{return false;}
    server_tokens clone()const{return *this;}
    int pos_next(int n)const{return n;}
    size_t size_up_to_pos(int n)const{return n;}
    void keep_first(int n){resize(n);}
    int get_common_prefix(const server_tokens &other)const{
        return std::mismatch(begin(),end(),other.begin(),other.end()).first-begin();
    }
};
struct common_prompt_checkpoint {
    int id_task=1,n_tokens=0,pos_min=0,pos_max=0;
    bool pinned=false;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11;
    common_state_data data_tgt,data_dft,data_spec;
    bool load_tgt(llama_context *p,int,int flags)const{
        assert(p->hi>=n_tokens-1 && flags==LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
        p->load(n_tokens);return true;
    }
    bool load_dft(llama_context *p,int,int flags)const{
        assert(flags==LLAMA_STATE_SEQ_FLAGS_NONE);p->load(n_tokens);return true;
    }
};
#include "state.inc"
enum class incr_load_mode{none};
struct Plan{incr_load_mode mode;};
template<class...A>Plan plan_incremental_load(A&&...){return {};}
template<class...A>bool read_checkpoints_file(A&&...){std::abort();}
template<class...A>bool read_disk_blob_stream(A&&...){std::abort();}
template<class...A>bool load_incremental(A&&...){std::abort();}
template<class...A>bool checkpoints_have_arena_alloc(A&&...){return false;}
bool is_arena_alloc(size_t){return false;}
void maybe_ps5lm_heap_trim(){}
int64_t ggml_time_us(){return 0;}
bool lora_should_clear_cache(const std::vector<int>&a,const std::vector<int>&b){return a!=b;}
struct server_prompt_cache {
    std::list<server_prompt_cache_state> states;
    ps5lm_ssd::Writer writer11;
    struct {std::atomic<size_t> disk_hits{},bytes_read{},last_load_ms{},ram_hits{};} metrics_;
    struct Job{int state_id;};Job *spill_job_=nullptr;
    void reap_shadow_spill(bool){}
    void cancel_shadow_spill(bool,bool){}
    void release_slot_lineage(int,bool){}
    void refresh_gauge_atomics(){}
    int removed=0;
    void defer_remove_disk_file(server_prompt_cache_state &st){removed=st.id;}
    bool load(server_prompt&,const server_tokens&,const std::vector<int>&,llama_context*,llama_context*,
              int32_t,std::vector<uint8_t>*,int,const std::function<void()>&);
};
#include "load.inc"

struct Case {
    llama_context t,d{true};
    server_prompt_cache cache;
    server_prompt prompt;
    server_tokens input=server_tokens(22749,2);
    int clears=0;
    std::vector<uint8_t> spec{99};
    server_prompt_cache_state &add(int n,int prefix,int count,int point=13000) {
        auto &s=cache.states.emplace_back();
        s.id=cache.states.size();s.disk_is_seq_file=true;
        const auto key=std::to_string(s.id);
        s.disk_path=key+".seq";s.disk_path_dft=key+".draft";
        s.disk_size_tgt=s.disk_size_dft=sizeof(n);
        for(auto path:{s.disk_path,s.disk_path_dft}){
            async_disk_stream_writer w(65536,2,0);
            assert(w.open(path)&&w.write(&n,sizeof(n))&&w.finish());
            s.disk_hash_tgt=s.disk_hash_dft=w.checksum();
        }
        s.prompt.tokens=server_tokens(n,1);
        std::fill_n(s.prompt.tokens.begin(),prefix,2);
        for(int i=0;i<count;++i){
            auto p=std::make_shared<common_prompt_checkpoint>();
            p->n_tokens=point-count+i+1;p->pos_min=p->pos_max=p->n_tokens-1;
            p->data_tgt={1};p->data_dft={2};p->data_spec={3};
            assert(cache.writer11.post(*p,key+"-"+std::to_string(i)+".chk"));
            cache.writer11.finish();
            s.prompt.checkpoints.push_back(p);
        }
        assert(!s.has_ram()&&!s.restorable19(true));
        return s;
    }
    bool run(){return cache.load(prompt,input,{},&t,&d,0,&spec,81,[&]{++clears;});}
    void failed(){
        assert(!run() && prompt.tokens.empty() && cache.removed==0 && !cache.states.empty());
        assert(t.hi==-1 && d.hi==-1 && clears && spec.empty());
    }
};
int main(){
    for(int count:{0,1,16}){
        Case c;c.add(13658,13658,count);
        assert(c.run() && c.t.loads==1 && c.d.loads==1 && c.prompt.n_tokens()==13658);
        assert(c.cache.removed==1 && c.cache.metrics_.disk_hits==1);
    }
    for(int count:{1,16}){
        Case c;c.add(47026,13658,count);
        assert(c.run() && c.prompt.n_tokens()==13000 && c.t.loads==2 && c.d.loads==2 && c.spec.at(0)==3);
    }
    {Case c;c.add(47026,13658,0);c.failed();assert(!c.t.loads);}
    {Case c;c.add(47026,13658,1,10000);c.add(65402,13658,1,13000);
     assert(c.run() && c.cache.removed==2 && c.prompt.n_tokens()==13000);}
    {Case c;c.add(47026,13658,1);auto &s=c.add(65402,13658,1,13500);s.disk_hash_dft++;
     assert(c.run() && c.clears>=2 && c.cache.removed==1 && c.prompt.n_tokens()==13000 && c.cache.states.front().id==2);}
    {Case c;auto&s=c.add(65402,13658,2);std::ofstream(s.prompt.checkpoints.back()->ssd11->path)<<"bad";
     assert(c.run() && c.prompt.n_tokens()==12999);}
    {Case c;c.add(65402,22749,1,22749);c.failed();} // exact replay needs logits
    {Case c;c.add(65402,22749,1,22000);assert(c.run() && c.prompt.n_tokens()==22000);}
    {Case c;auto&s=c.add(47026,13658,1);s.prompt.checkpoints.back()->ssd11->state=-1;c.failed();}
    {Case c;auto&s=c.add(47026,13658,1);s.prompt.checkpoints.back()->ssd11->sizes[1]=0;c.failed();}
    {Case c;c.add(47026,13658,1);c.prompt.tokens=server_tokens(13500,2);
     c.t.load(13500);c.d.load(13500);assert(c.run() && !c.cache.removed && c.prompt.n_tokens()==13500);}
    for(int fault=0;fault<9;++fault){
        Case c;auto &s=c.add(47026,13658,1);
        switch(fault){
            case 0:s.disk_hash_tgt++;break;
            case 1:s.disk_hash_dft++;break;
            case 2:s.disk_size_dft++;break;
            case 3:std::remove(s.disk_path.c_str());break;
            case 4:c.t.empty=true;break;
            case 5:c.d.short_swa=true;break;
            case 6:c.d.short_read=true;break;
            case 7:c.t.short_read=true;break;
            case 8:std::remove(s.prompt.checkpoints.back()->ssd11->path.c_str());break;
        }
        c.failed();
    }
    for(int fault=0;fault<4;++fault){
        Case c;int n=13658;auto &s=c.add(n,n,1);
        s.data=std::make_shared<server_prompt_data>();
        auto &m=s.data->main;m.resize(sizeof(n));memcpy(m.data(),&n,sizeof(n));s.data->drft=m;
        s.seal19.capture(*s.data);
        if(fault==1)m[0]^=1;
        if(fault==2)s.data->drft[0]^=1;
        if(fault==3)s.data->drft.clear();
        if(fault==1||fault==2)c.failed();
        else {assert(c.run() && c.t.loads==1 && c.d.loads==1);assert(c.cache.metrics_.ram_hits==(fault==0));}
    }
    assert(!(ps5lm19::Rank{13000,100ull<<20,2}.wins({12990,0,1})));
    std::cout<<"V19 host cache cases passed\n";
}
