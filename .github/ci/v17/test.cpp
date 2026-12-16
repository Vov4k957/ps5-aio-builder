// SPDX-License-Identifier: MIT
#include "ps5lm-roles.hpp"
#include <cassert>
#include <deque>
#include <map>
#include <memory>
#include <string>
#include <vector>
#include <iostream>
using namespace ps5lm17;
struct Task { Role role17; int id; };
struct Ctx {};
using llama_context=Ctx;
using llama_pos=int;
enum { LLAMA_STATE_PARK_ATTN, LLAMA_STATE_PARK_IDX, LLAMA_STATE_PARK_RECR };
struct server_tokens {
    int count=64;
    size_t size() const { return count; }
    int pos_next(int p) const {return p;}
};
struct Ticket {
    struct { int value=1; int load() const {return value;} } state;
    size_t sizes[3]={10,12,4};
};
struct CP {std::shared_ptr<Ticket> ssd11; int n_tokens=48,pos_max=47,pos_min=47;};
struct disk_recr_ckpt {void *file=nullptr; int n_tokens=0,dft_size=0,pos_min=0,pos_max=0;};
struct Segment { int kv_begin=0,kv_end=64; bool idx_file=true; };
struct Tail { void *file=this; int pos_min=63; };
struct server_prompt_cache_state {
    bool disk_is_incremental=true;
    int disk_park_parts=7,disk_idx_kpool=4,disk_idx_pool_end=64,disk_n_kv=64;
    bool disk_dft_tail_file=true;
    int disk_dft_tail_raw_size=12;
    Tail disk_recr_tail,disk_idx_tail;
    std::vector<Segment> disk_attn_segs{{}};
    std::vector<disk_recr_ckpt> disk_recr_ckpts;
    struct { server_tokens tokens; std::vector<std::shared_ptr<CP>> checkpoints; } prompt;
};
#include "plan.inc"
int main() {
    using H=std::map<std::string,std::string>;
    for (auto h:{"X-PS5LM-Task","x-ps5lm-task"}) {
        assert(role(H{{h,"chat"}},"memory_hint")==Role::chat);
        assert(role(H{{h,"extract"}},"unknown")==Role::extract);
        assert(role(H{{h,"generation"}},"unknown")==Role::generation);
        assert(role(H{{h,"recall"}},"unknown")==Role::recall);
        assert(role(H{{h,"?"}},"unknown")==Role::chat);
    }
    assert(role(H{},"memory_hint")==Role::extract);
    std::deque<Task> q;
    auto push=[&](Role r,int id){enqueue(q,Task{r,id},[](const Task &t){return t.id>0;});};
    push(Role::extract,1);push(Role::side,2);push(Role::recall,3);push(Role::chat,4);
    push(Role::generation,5);push(Role::chat,0);push(Role::chat,6);
    for (int i:{3,4,1,2,5,0,6}) {assert(q.front().id==i);q.pop_front();}
    Context v;
    assert(v.shown(41100,true)==41100);
    v.finish(44527,false);
    for(Role r:{Role::recall,Role::generation,Role::extract,Role::side}){
        v.owner=r;
        assert(v.shown(19414,true)==44527);
        v.finish(19414,false);assert(v.shown(0,false)==44527);
    }
    v.owner=Role::chat;v.finish(20,true);assert(v.chat==44527);
    v.finish(45492,false);assert(v.chat==45492);
    server_prompt_cache_state st;
    Ctx draft;
    auto hit=[&](int n, bool paired=true) {
        return plan_incremental_load(st,n,server_tokens{75},paired ? &draft : nullptr).mode;
    };
    assert(hit(64)==incr_load_mode::case1_tail);
    assert(hit(51)==incr_load_mode::none);
    auto point=std::make_shared<CP>();
    point->ssd11=std::make_shared<Ticket>();
    st.prompt.checkpoints.push_back(point);
    assert(hit(51)==incr_load_mode::case1_tail);
    assert(hit(51,false)==incr_load_mode::none);
    assert(hit(46)==incr_load_mode::none);
    for (int i:{-1,0}) {
        point->ssd11->state.value=i;
        assert(hit(51)==incr_load_mode::none);
    }
    point->ssd11->state.value=1;
    point->ssd11->sizes[1]=0;
    assert(hit(51)==incr_load_mode::none);
    std::cout<<"V17: foreground FIFO, task roles, chat/slot counts and partial paired lookup OK\n";
}
