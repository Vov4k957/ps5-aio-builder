// SPDX-License-Identifier: MIT
#pragma once
#include "ps5lm-v22.h"
#include "ps5lm-v15.h"

// Only the scheduler owns the L/E data. yield_to_queue executes graph work
// synchronously on that thread. No APR callback owns a pointer to these bins.
namespace ps5lm23 {
using ps5lm13::U;
using ps5lm13::us;
using ps5lm13::log;
struct Bin {
    U calls=0, rows=0, min_rows=0,max_rows=0, wall=0, split_a=0, split_b=0, plain=0, zero=0;
    U plans=0, hot=0, partial=0, cold=0, ranges=0, bytes=0, finish=0, copy=0;
    U sync=0, pf=0, drain=0, hits=0, misses=0, submitted=0, predicted=0;
    U waits=0, unused=0, stale=0, ranges_sync=0, ranges_pf=0;
    U dispatched=0, host_submit=0, ready=0, gap=0, samples=0, sample_time=0;
    U recorded=0, used=0, aborted=0, sparse=0, dense=0, head=0, head_rows=0;
};
inline int bucket(U n) {return !n?0:n<=8?1:n<=31?2:n<=64?3:4;}
struct Request {
    U epoch=0, lost=0, unmatched=0;
    int task=-1;
    bool single=false, bad=false;
    Bin bins[5][5]{};
};
inline thread_local Request request;
inline thread_local Bin *current=nullptr;
inline thread_local U last_ready=0;
inline U epoch(){return request.epoch;}
inline bool owns(U tag){return tag && tag==epoch() && request.single && request.task>=0;}
inline void reset(){
    // Even entries with only a plan or a prediction, skipped by drain.
    for(auto &phase:ps5lm22::layers)for(auto &layer:phase)layer={};
    for(auto &map:ps5lm22::route)map.n=map.slots=0;
    current=nullptr;last_ready=0;
}
inline void begin(int id,bool single){
    if(!ps5lm22::detail())return;
    const auto start=us();
    reset();
    const U next=epoch()+1;
    request={};request.epoch=next?next:1;request.task=id;request.single=single;
    request.lost=ps5lm22::dropped;request.unmatched=ps5lm22::unmapped;
    log("begin23 task=%d epoch=%llu single=%d sample=%d shadow=%d reset_us=%llu",
        id,epoch(),int(single),int(ps5lm22::collect()),int(ps5lm22::shadow()),us()-start);
}
inline bool eligible(int id,bool cancelled){
    return !cancelled && !request.bad && owns(epoch()) && request.task==id &&
        request.lost==ps5lm22::dropped && request.unmatched==ps5lm22::unmapped;
}
// The server's phase boundaries bracket work, including synchronization if
// the original operation required it. Durations overlap and are not additive.
struct Phase {
    U tag=0, start=0, rec=0, used=0, aborted=0;
    ps5lm15::Counts first{};
    Bin *bin=nullptr;
    Phase(int phase,U n){
        if(!owns(epoch()) || phase<1 || phase>4)return;
        tag=epoch();bin=&request.bins[phase][bucket(n)];
        current=bin;last_ready=0;if(!bin->calls || n<bin->min_rows)bin->min_rows=n;
        if(n>bin->max_rows)bin->max_rows=n;
        bin->calls++;bin->rows+=n;
        rec=ps5lm22::vk_ok.load();used=ps5lm22::vk_use.load();
        aborted=ps5lm13::stats().prerecord_abort.load();
        first=ps5lm15::Counts::sample();start=us();
    }
    void finish(bool ok){
        if(!bin || !owns(tag))return;
        const auto d=ps5lm15::Counts::sample().since(first);
        auto &b=*bin;
        b.wall+=us()-start;b.sync+=d.sync_wait;b.pf+=d.pf_wait;b.drain+=d.drain;
        b.hits+=d.pf_hit;b.misses+=d.pf_miss;b.submitted+=d.sync_bytes;b.predicted+=d.pf_bytes;
        b.recorded+=ps5lm22::vk_ok.load()-rec;b.used+=ps5lm22::vk_use.load()-used;
        b.aborted+=ps5lm13::stats().prerecord_abort.load()-aborted;
        request.bad|=!ok || d.errors!=0;
        current=nullptr;last_ready=0;bin=nullptr;
    }
    ~Phase(){finish(false);}
};
inline void plan(U hits,U misses) {
    if(!current)return;
    ++current->plans;
    if(!misses)++current->hot;else if(hits)++current->partial;else ++current->cold;
}
inline void ready(U tag,U ranges,U bytes,U wait) {
    if(!current || !owns(tag))return;
    current->ranges+=ranges;current->bytes+=bytes;current->finish+=wait;
    ++current->ready;last_ready=us();
}
inline U dispatch(){
    if(!current)return 0;
    const auto stamp=us();
    if(last_ready){current->gap+=stamp-last_ready;last_ready=0;}
    ++current->dispatched;
    return stamp;
}
inline void save(int id){
    for(int p=1;p<=4;p++)for(int k=0;k<=4;k++){
        const auto &b=request.bins[p][k];
        if(!b.calls)continue;
        ps5lm22::row("B\t%d\t%llu\t%d\t%d",id,epoch(),p,k);
        for(U v:{b.calls,b.rows,b.wall,b.split_a,b.split_b,b.plain,b.zero,b.plans,b.hot,b.partial,b.cold,
                b.ranges,b.bytes,b.finish,b.copy,b.sync,b.pf,b.drain,b.hits,b.misses,b.submitted,b.predicted,
                b.waits,b.unused,b.stale,b.ranges_sync,b.ranges_pf,b.dispatched,b.host_submit,b.ready,b.gap,
                b.samples,b.sample_time,b.recorded,b.used,b.aborted,b.sparse,b.dense,b.head,b.head_rows,b.min_rows,b.max_rows})
            ps5lm22::row("\t%llu",v);
        ps5lm22::row("\n");
    }
}
inline void end(int id,bool cancelled){
    if(!ps5lm22::detail())return;
    // A stale completion must not even clear the next request's data.
    if(request.task!=id && request.single)return;
    const auto start=us();
    const auto before=ps5lm22::overhead;
    bool ok=eligible(id,cancelled);
    if(ok){
        save(id);
        ps5lm22::drain(id);
        auto f=ps5lm22::datafile();
        ok=eligible(id,false) && f && !std::ferror(f) && std::fflush(f)==0;
        if(ok){
            ps5lm22::row("Z\t%d\t%llu\t%d\t%d\n",id,epoch(),int(ps5lm22::collect()),int(ps5lm22::shadow()));
            ok=eligible(id,false) && std::fflush(f)==0 && !std::ferror(f);
        }
    }
    reset();
    request.task=-1;request.single=false;
    log("end23 task=%d epoch=%llu complete=%d cancelled=%d drain_us=%llu total_us=%llu dropped=%llu",
        id,epoch(),int(ok),int(cancelled),ps5lm22::overhead-before,us()-start,ps5lm22::dropped-request.lost);
}
}
