// SPDX-License-Identifier: MIT
#pragma once
#include "ps5lm-v22.h"
#include <map>
#include <tuple>
#include <cstdint>
#include <cmath>

namespace reap1 {
using ps5lm13::U;
struct Label { int id=0, source=0; };

// Only explicit numeric fields survive parsing. Never inspect messages or model output.
template<class Json> inline Label label(const Json & data) {
    const auto number=[](const Json & x,int source)->Label {
        if(x.is_number_integer())for(int i=1;i<=4;i++)if(x==i)return {i,source};
        return {};
    };
    if(data.contains("ps5lm_class_id"))return number(data.at("ps5lm_class_id"),1);
    if(data.contains("metadata")){
        const auto & m=data.at("metadata");
        if(m.is_object() && m.contains("ps5lm_class_id"))return number(m.at("ps5lm_class_id"),2);
    }
    return {};
}

// Only explicit v22 calibration may synchronously inspect a live MUL.
// stats/shadow have no safe compact post-fence capture on this backend.
inline bool enabled(){return ps5lm22::collect();}

constexpr int K=8;
constexpr unsigned max_rows=256, stride=1021;
static_assert(stride>=max_rows); // at most one selected row per eligible plan
struct TokenClock {
    unsigned until=0;
    int take(unsigned rows){
        if(until>=rows){until-=rows;return -1;}
        const int row=int(until);
        until+=stride-rows;
        return row;
    }
};
struct Sample {
    int layer=-1,phase=0,tokens=0,row=0,k=0;
    int ids[K]{};
    unsigned left=0,miss=0;
};
struct Sum { U n=0; double gate=0,norm=0; };
struct Request {
    int task=-1,role=0;
    U epoch=0,fp=0,stamp=0,dropped=0;
    Label tag{};
    TokenClock clock[4][ps5lm22::NL]{};
    Sample sample{};
    std::map<std::tuple<int,int,int>,Sum> bins;
    void discard(){
        if(sample.left)++dropped;
        sample={};
    }
};
// Same single scheduler thread as v23. No dependency on the inference RNG.
inline thread_local Request req;
inline unsigned draw(){
    static thread_local uint32_t state=0x86ce2135U;
    state^=state<<13;state^=state>>17;state^=state<<5;
    return state;
}
inline void begin(int task,U epoch,bool single,Label tag){
    if(!enabled())return;
    req={};
    if(!single || task<0 || !epoch || !ps5lm22::detail())return;
    req.task=task;req.epoch=epoch;req.tag=tag;req.role=ps5lm22::role.load();
    req.fp=ps5lm22::fingerprint.load();
    // Start each phase/layer independently. Never draw once per plan.
    for(auto &phase:req.clock)for(auto &c:phase)c.until=draw()%stride;
}

// Called once after the LRU plan, never again during phase-2 publication.
// Preserve router order, not slot indices. A token row contains up to K routes.
template<class Fills> inline void plan(U epoch,int task,int phase,int layer,int64_t tokens,int k,
        const int32_t *ids,size_t size,const Fills &fills,bool routed){
    if(req.task<0)return;
    req.discard();
    if(!routed || req.epoch!=epoch || task!=req.task || phase<1 || phase>4 ||
       unsigned(layer)>=ps5lm22::NL || k<=0 || k>K || tokens<=0 || tokens>max_rows)return;
    const int row=req.clock[phase-1][layer].take(unsigned(tokens));
    if(row<0)return;
    if(!ids || size!=size_t(tokens)*k){++req.dropped;return;}
    Sample s;
    s.layer=layer;s.phase=phase;s.tokens=int(tokens);s.row=row;s.k=k;
    for(int j=0;j<k;j++){
        const int e=ids[s.row*k+j];
        if(unsigned(e)>=ps5lm22::NE){++req.dropped;return;}
        for(int i=0;i<j;i++)if(e==s.ids[i]){++req.dropped;return;}
        s.ids[j]=e;
        for(const auto &f:fills)if(f.expert==e)s.miss|=1u<<j;
    }
    s.left=(1u<<k)-1;
    req.sample=s;
}
inline bool add(int rank,float gate,const float *weighted,size_t width){
    const auto &s=req.sample;
    if(!std::isfinite(gate) || !width)return false;
    double sq=0;
    for(size_t j=0;j<width;j++){
        const double v=weighted[j];
        sq+=v*v;
    }
    if(!std::isfinite(sq))return false;
    auto &b=req.bins[{s.phase,s.layer,s.ids[rank]}];
    b.gate+=gate;b.norm+=std::sqrt(sq);++b.n;
    return true;
}

struct Writer {
    FILE *file=nullptr;
    U bytes=0;
    static constexpr U limit=64ULL<<20;
    bool failed=false;
    template<class... Args> bool row(const char *fmt,Args... args){
        if(!file || failed)return false;
        char line[256];
        const int n=std::snprintf(line,sizeof(line),fmt,args...);
        if(n<=0 || size_t(n)>=sizeof(line) || bytes+U(n)>limit ||
           std::fwrite(line,1,size_t(n),file)!=size_t(n)){
            failed=true;return false;
        }
        bytes+=U(n);
        return true;
    }
    void open(const char *path,U run){
        if(file || failed)return;
        file=ps5lm22::open_log(path);
        if(!file || !row("PS5LMREAP1\t%llu\n",run))failed=true;
    }
    bool emit(const Request &r,bool valid,bool sample){
        if(!row("T\t%d\t%llu\t%llu\t%d\t%d\t%llu\t%d\t%d\n",r.task,r.fp,r.epoch,
                r.role,int(sample),r.stamp,r.tag.id,r.tag.source))return false;
        U count=0,lost=r.dropped;
        for(const auto &item:r.bins){
            const auto [p,l,e]=item.first;
            const auto &b=item.second;
            // Reserve a trailer even when a run fills the file.
            if(bytes+512>limit){lost+=r.bins.size()-count;break;}
            if(!row("A\t%d\t%llu\t%d\t%d\t%d\t%llu\t%.17g\t%.17g\n",
                    r.task,r.epoch,p,l,e,b.n,b.gate,b.norm))return false;
            ++count;
        }
        if(std::fflush(file)!=0 || std::ferror(file)){failed=true;return false;}
        if(!row("Z\t%d\t%llu\t%llu\t%d\t%llu\n",r.task,r.epoch,count,int(valid && !lost),lost))return false;
        if(std::fflush(file)!=0 || std::ferror(file))failed=true;
        return !failed && !lost;
    }
};
inline void finish(int task,U epoch,bool valid,U stamp){
    if(!enabled() || req.task<0 || req.task!=task || req.epoch!=epoch)return;
    // Without a native T there is no join key. Do not open, rotate or append.
    if(!stamp){req={};return;}
    req.discard();
    req.stamp=stamp;
    static Writer out;
    out.open("/data/PS5LM/expert-reap-v1.tsv",ps5lm13::stats().run);
    if(!out.emit(req,valid,ps5lm22::collect()))
        ps5lm13::log("reap1 task=%d epoch=%llu dropped=%llu io=%d",task,epoch,req.dropped,int(out.failed));
    req={};
}
} // namespace reap1
