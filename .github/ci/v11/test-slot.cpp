// SPDX-License-Identifier: MIT
// Compile the actual slot appendix handlers from both revisions with a small
// substitute for the GPU state. No model or console is needed for this test.
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <unistd.h>
namespace fs=std::filesystem;
using namespace ps5lm_ssd;
#define SLT_WRN(...) ((void)0)
#define SLT_INF(...) ((void)0)
struct common_prompt_checkpoint {
    int64_t n_tokens=0;
    int32_t pos_min=0, pos_max=0, id_task=-1;
    bool pinned=false;
    std::shared_ptr<Ticket> ssd11;
    std::vector<uint8_t> data_tgt,data_dft,data_spec;
    bool load_dft(void *,int,int) { return false; }
    void clear_dft() { data_dft.clear(); }
};
struct server_slot {
    int id=0;
    struct { std::list<std::shared_ptr<const common_prompt_checkpoint>> checkpoints; } prompt;
};
constexpr int LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY=1;
static int llama_get_memory(void *) { return 0; }
static void llama_memory_seq_rm(int,int,int,int) {}
struct Harness {
    void *ctx_dft=nullptr;
    struct { int n_ctx_checkpoints=16; } params_base;
};
struct V10 : Harness {
#include "slot-v10.inc"
};
struct Cache {
    Writer writer11;
    fs::path dir;
    size_t next=0, limit=1<<20;
    bool queue_checkpoint11(common_prompt_checkpoint &cp) {
        return fits(writer11.bytes(),cp.data_tgt.size()+cp.data_spec.size(),limit) &&
            writer11.post(cp,(dir/(std::to_string(++next)+".chk")).string());
    }
};
struct V11 : Harness {
    Cache cache;
    Cache *prompt_cache=&cache;
    bool disk_points11() const { return params_base.n_ctx_checkpoints>0; }
    auto open_point11(std::shared_ptr<const common_prompt_checkpoint> p) const {
        return prompt_cache->writer11.read(p);
    }
#include "slot-v11.inc"
};
std::string bytes(const std::string &name) {
    std::ifstream in(name,std::ios::binary);
    return {std::istreambuf_iterator<char>(in),{}};
}
int main() {
    const auto dir=fs::temp_directory_path()/("v11slot-"+std::to_string(getpid()));
    assert(fs::create_directory(dir));
    const std::string old=dir/"old",file=dir/"slot";
    V10 v10;
    V11 v11;
    v11.cache.dir=dir;
    server_slot src,slot,back;
    for (int i=1;i<=16;i++) {
        auto cp=std::make_shared<common_prompt_checkpoint>();
        cp->n_tokens=i*2048;
        cp->pos_min=cp->pos_max=cp->n_tokens-1;
        cp->data_tgt.assign(37,i);
        cp->data_spec.assign(5,i+1);
        src.prompt.checkpoints.push_back(cp);
    }
    std::ofstream(old)<<"base";
    size_t n=0,m=0;
    assert(v10.save_slot_checkpoints(old,src,n));
    assert(v11.load_slot_checkpoints(old,4,slot)==n);
    auto &list=slot.prompt.checkpoints;
    assert(indexed(list) && list.size()==16 && v11.cache.writer11.bytes()==16*42);
    std::ofstream(file)<<"previous";
    { SlotWrite t(file); std::ofstream(t.temp)<<"partial"; }
    assert(bytes(file)=="previous");
    { SlotWrite t(file); assert(!t.publish()); }
    assert(bytes(file)=="previous");
    {
        SlotWrite t(file);
        std::ofstream(t.temp)<<"base";
        assert(v11.save_slot_checkpoints(t.temp,slot,m) && n==m && t.publish());
    }
    assert(bytes(old)==bytes(file));
    list.clear();
    assert(v11.cache.writer11.bytes()==0);
    assert(v10.load_slot_checkpoints(file,4,back)==m && back.prompt.checkpoints.size()==16);
    for (int cap:{16,8,2,1,0}) {
        v11.params_base.n_ctx_checkpoints=cap;
        assert(v11.load_slot_checkpoints(file,4,slot)==n && list.size()==size_t(cap));
        if (cap>1) assert(v11.open_point11(list.front())->data_tgt[0]==1);
        if (cap) assert(v11.open_point11(list.back())->data_tgt[0]==16);
        list.clear();
    }
    v11.params_base.n_ctx_checkpoints=16;
    v11.cache.limit=84;
    assert(v11.load_slot_checkpoints(file,4,slot)==n && list.size()==2);
    fs::remove(list.front()->ssd11->path);
    { SlotWrite t(file); std::ofstream(t.temp)<<"base";
      assert(v11.save_slot_checkpoints(t.temp,slot,m) && t.publish()); }
    assert(v10.load_slot_checkpoints(file,4,back)==m && back.prompt.checkpoints.size()==1);
    assert(back.prompt.checkpoints.front()->data_tgt.front()==2);
    fs::resize_file(file,fs::file_size(file)-1);
    assert(v11.load_slot_checkpoints(file,4,slot)==0 && list.size()==2);
    list.clear();
    assert(v11.cache.writer11.bytes()==0);
    fs::remove(old); fs::remove(file); assert(fs::is_empty(dir)); fs::remove(dir);
    std::cout<<"Slot: v10-v11 byte equality, reduced caps, budget, failed writes and missing payload OK\n";
}
