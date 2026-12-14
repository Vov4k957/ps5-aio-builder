// SPDX-License-Identifier: MIT
// Compile the server's actual rewind and slot readers/writers with in-memory
// stand-ins for llama sequence I/O. Use the real asynchronous SSD path.
#include "ps5lm-pair.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <unistd.h>
namespace fs=std::filesystem;
using namespace ps5lm_ssd;
#define SLT_WRN(...) ((void)0)
#define SLT_INF(...) ((void)0)
#define SRV_INF(...) ((void)0)
#define SRV_WRN(...) ((void)0)
using llama_pos=int32_t;
enum { LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY=1, LLAMA_STATE_SEQ_FLAGS_NONE=0, LLAMA_DFLASH_VARIANT_DFLASH2=1 };
struct Mem {
    int lo=-1,hi=-1;bool fail=false;
    void set(int n){lo=std::max(0,n-2048);hi=n-1;}
};
static Mem *llama_get_memory(Mem *p){return p;}
static int llama_memory_seq_pos_max(Mem *p,int){return p->hi;}
static int llama_memory_seq_pos_min(Mem *p,int){return p->lo;}
static int llama_model_n_swa(Mem*) {return 2048;}
static int llama_model_dflash_variant(Mem*){return 1;}
static bool llama_memory_seq_rm(Mem*p,int,int,int){p->lo=p->hi=-1;return true;}
static size_t llama_state_seq_get_size_ext(Mem*,int,int) {return 2;}
static size_t llama_state_seq_get_data_ext(Mem*m,uint8_t *p,size_t n,int,int) {
    p[0]=(m->hi+1)/2048; p[1]=7;return m->fail?0:n;
}
static size_t llama_state_seq_set_data_ext(Mem*m,uint8_t *p,size_t n,int,int) {
    if(m->fail || n!=2 || p[1]!=7) return 0;
    m->set(p[0]*2048);return n;
}
struct Spec {
    int applied=0;
    Spec* get() const{return const_cast<Spec*>(this);}
};
static void common_speculative_get_state(Spec*,int,std::vector<uint8_t>&v){v={5,6};}
static void common_speculative_set_state(Spec*s,int,const std::vector<uint8_t>&v){s->applied=v.empty()?0:v[0];}
static bool llama_ps5lm_retry_checkpoint(Mem*m,int,int n,const uint8_t*p,size_t) {
    if(m->fail || p[0]*2048!=n) return false;
    m->set(n);return true;
}
struct common_prompt_checkpoint {
    int64_t n_tokens=0;
    int32_t pos_min=0,pos_max=0,id_task=-1;bool pinned=false;
    std::shared_ptr<Ticket> ssd11;
    std::vector<uint8_t> data_tgt,data_dft,data_spec;
    bool load_tgt(Mem*m,int,int flags) const {
        assert(flags==LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
        if(m->fail) return false;
        m->set(data_tgt.at(0)*2048);return true;
    }
    bool load_dft(Mem*m,int,int flags) const {
        assert(flags==LLAMA_STATE_SEQ_FLAGS_NONE);
        if(m->fail) return false;
        m->set(data_dft.at(0)*2048);return true;
    }
    void clear_dft(){data_dft.clear();}
};
#define SRV_TRC(...) ((void)0)
struct server_prompt_reuse {
    int n_past=0,pos_next=0;
    std::shared_ptr<const common_prompt_checkpoint> ckpt;
};
struct server_prompt {
    struct {
        int pos_next(int n)const{return n;}
        size_t size_up_to_pos(int n)const{return size_t(n);}
    }tokens;
    std::list<std::shared_ptr<const common_prompt_checkpoint>> checkpoints;
    int n_tokens()const{return 32768;}
    server_prompt_reuse get_reuse(int32_t,bool,int32_t,llama_pos)const;
};
#include "reuse12.inc"
struct server_slot {
    int id=0;
    server_prompt prompt;
};
struct Cache {
    Writer writer11;
    fs::path dir;
    size_t next=0,limit=1<<20;
    bool disk_disabled=false;
    bool queue_checkpoint11(common_prompt_checkpoint &cp){
        return fits(writer11.bytes(),cp.data_tgt.size()+cp.data_dft.size()+cp.data_spec.size(),limit) &&
            writer11.post(cp,(dir/(std::to_string(++next)+".chk")).string());
    }
};
static int64_t ggml_time_us(){return 0;}
struct Server {
    Mem t,d;Mem *ctx_tgt=&t,*ctx_dft=&d,*model_dft=&d;
    Cache cache;Cache *prompt_cache=&cache;
    struct {int n_ctx_checkpoints=16;} params_base;
    Spec spec;
    uint64_t profile=1234;
    uint64_t sys_cache_fingerprint()const{return profile;}
#include "slot12.inc"
};
static void corrupt(const std::string &name,size_t n){
    std::fstream f(name,std::ios::in|std::ios::out|std::ios::binary);
    f.seekg(n);int b=f.get();assert(b!=EOF);f.seekp(n);f.put(char(b^1));f.close();assert(f);
}
int main(){
    const auto root=fs::temp_directory_path()/("v12pairs-"+std::to_string(getpid()));
    assert(fs::create_directory(root));
    const std::string file=root/"slot";
    Server r;r.cache.dir=root;server_slot a,b,c;
    assert(r.paired12() && r.disk_points11());
    assert(ps5lm_pair::covers(98304,96256,98303,2048,true));
    assert(!ps5lm_pair::covers(4332,2286,4331,2048,true));
    assert(!ps5lm_pair::covers(4332,0,4330,2048,true));
    assert(!ps5lm_pair::covers(4332,0,4332,2048,true));
    assert(ps5lm_pair::covers(4332,0,4332,2048,false));
    for(int i=1;i<=16;i++) {
        auto cp=std::make_shared<common_prompt_checkpoint>();
        cp->n_tokens=i*2048;
        cp->pos_min=cp->pos_max=cp->n_tokens-1;
        cp->data_tgt.assign(37,i); cp->data_dft.assign(11,i); cp->data_spec.assign(5,i+1);
        assert(r.cache.queue_checkpoint11(*cp));
        a.prompt.checkpoints.push_back(cp);
    }
    assert(r.cache.writer11.bytes()==16*53);
    r.d.set(32768);r.t.set(32768);
    std::ofstream(file)<<"base";size_t x=0,y=0;
    assert(r.save_slot_checkpoints(file,a,x) && r.save_slot_draft(file,a,y) && x && y);
    assert(r.load_slot_checkpoints(file,4,b)==x && r.load_slot_draft(file,4+x,b)==y);
    auto &list=b.prompt.checkpoints;
    assert(indexed(list) && list.size()==16 && r.spec.applied==5);
    assert(b.prompt.get_reuse(32768,true,0,INT32_MAX).n_past==32768);
    assert(b.prompt.get_reuse(32768,false,0,INT32_MAX).n_past==30720);
    assert(b.prompt.get_reuse(2227,true,0,INT32_MAX).n_past==2048);
    assert(!b.prompt.get_reuse(2000,true,0,INT32_MAX).ckpt);
    corrupt(list.back()->ssd11->path,40); // bad draft on SSD
    assert(!r.open_point11(list.back()));
    assert(b.prompt.get_reuse(32768,true,0,INT32_MAX).n_past==30720);
    prune_failed(list);assert(list.size()==15);
    auto cp=r.open_point11(list.back()); assert(cp && cp->n_tokens==30720);
    assert(r.restore_pair12(*cp,b,false) && r.t.hi==30719 && r.t.hi==r.d.hi && r.spec.applied==16);
    r.d.fail=true;r.t.set(32768);
    assert(!r.restore_pair12(*cp,b,false) && r.t.hi==32767);
    r.d.fail=false;r.t.fail=true;r.spec.applied=0;
    assert(!r.restore_pair12(*cp,b,false) && !r.spec.applied);
    r.t.fail=false;
    auto bad=*cp;bad.data_dft[0]=10;
    assert(!r.restore_pair12(bad,b,true) && !r.spec.applied);
    bad.data_dft.clear();assert(!r.restore_pair12(bad,b,false));
    assert(r.restore_pair12(*cp,b,true) && r.d.hi==r.t.hi);
    auto first=r.open_point11(list.front());
    assert(first && r.restore_pair12(*first,b,true) && r.d.hi==2047 && r.t.hi==2047);
    r.params_base.n_ctx_checkpoints=2;
    assert(r.load_slot_checkpoints(file,4,c)==x && c.prompt.checkpoints.size()==2);
    assert(c.prompt.checkpoints.front()->n_tokens==2048 && c.prompt.checkpoints.back()->n_tokens==32768);
    r.params_base.n_ctx_checkpoints=16;
    r.t.set(32768); r.d.set(32768);
    r.profile++;assert(!r.load_slot_draft(file,4+x,c));r.profile--;
    assert(r.load_slot_draft(file,4+x,c)==y);
    corrupt(file,4+x-10); // corrupt one optional pair, preserve other 15 and the live state
    assert(r.load_slot_checkpoints(file,4,c)==x && c.prompt.checkpoints.size()==15);
    assert(r.load_slot_draft(file,4+x,c)==y);
    corrupt(file,4+x+y-1);assert(!r.load_slot_draft(file,4+x,c));
    fs::resize_file(file,4+x+y-3);assert(!r.load_slot_draft(file,4+x,c));
    r.ctx_dft=nullptr;
    assert(!r.paired12() && r.disk_points11());
    assert(!r.load_slot_checkpoints(file,4,c));
    for(auto &e:a.prompt.checkpoints)assert(!e->data_tgt.size() && !e->data_dft.size());
    b.prompt.checkpoints.clear(); c.prompt.checkpoints.clear(); a.prompt.checkpoints.clear();
    r.cache.writer11.finish();assert(!r.cache.writer11.bytes());
    fs::remove_all(root);
    std::cout<<"V12 paired SSD, 16 points, earlier retry, partial failures, live draft and slot integrity passed\n";
}
