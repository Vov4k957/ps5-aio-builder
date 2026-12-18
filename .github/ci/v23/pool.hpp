// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstddef>
#include <mutex>
#include <string>

namespace pool23 {
using Bytes=unsigned long long;
constexpr Bytes unit=65536, MiB=1ULL<<20;
struct View {
    Bytes total=0, free=0, largest=0, digest=1469598103934665603ULL;
    unsigned ranges=0, probes=0;
    bool complete=false, valid=false;
    int error=0;
    float fraction() const{return total?float(double(free)/double(total)):0.f;}
    std::string label() const{
        if(!valid)return "Свободно —";
        return std::string(complete?"Свободно ":"Свободно (оценка) ")+std::to_string(free/MiB)+" МБ";
    }
};
// A returned block partitions its search interval into two disjoint
// remainders. Walk the smaller first to bound stack usage logarithmically.
template<class Query> View walk(int64_t total,Query &query,unsigned budget){
    View v;
    if(total<=0 || Bytes(total)%unit)return v;
    v.total=Bytes(total);
    struct Range {int64_t lo,hi;};
    Range stack[64];unsigned top=0;
    stack[top++]={0,total};
    while(top){
        if(v.probes>=budget){v.error=-1;return v;}
        const auto r=stack[--top];
        int64_t at=-1;size_t len=0;
        ++v.probes;
        const int rc=query(r.lo,r.hi,&at,&len);
        if(rc){v.error=rc;return v;}
        if(!len){v.valid=true;continue;}
        if(at<r.lo || at>=r.hi || len>size_t(r.hi-at) || Bytes(at)%unit || len%unit ||
           (v.ranges && len>v.largest)){
            v.error=-2;return v;
        }
        v.valid=true;
        if(!v.ranges)v.largest=len;
        ++v.ranges;v.free+=len;
        v.digest=((v.digest^Bytes(at))*1099511628211ULL^len)*1099511628211ULL;
        Range a{r.lo,at}, b{at+int64_t(len),r.hi};
        if(a.hi-a.lo<b.hi-b.lo)std::swap(a,b);
        if(top>62){v.error=-3;return v;}
        if(a.lo<a.hi)stack[top++]=a;
        if(b.lo<b.hi)stack[top++]=b;
    }
    v.complete=true;
    return v;
}
template<class Query> View sample(int64_t total,Query query,unsigned budget=512){
    const View a=walk(total,query,budget);
    if(!a.complete)return a;
    auto b=walk(total,query,budget);
    b.probes+=a.probes;
    if(b.complete && (a.digest!=b.digest || a.free!=b.free || a.ranges!=b.ranges || a.largest!=b.largest)){
        b.complete=false;b.error=-4;
    }
    return b;
}
struct Layout {
    Bytes scratch=0,sync=0,prefetch=0,read=0,write=0,lattice=0,output=0,features=0;
    // Capacities already charged to the pool, never added to used bytes.
};
struct Peak {
    View view{};
    Layout layout{};
    Bytes used=0;
    unsigned accepted=0,incomplete=0;
    bool observe(const View &v,Layout now){
        if(!v.complete || !v.valid || v.free>v.total){++incomplete;return false;}
        ++accepted;
        if(accepted>1 && v.total-v.free<=used)return false;
        view=v;layout=now;used=v.total-v.free;return true;
    }
    // Screening only. No allocations or changes to the live KV/rollback plan.
    bool can_fit(const View &v,Bytes need,Bytes align,Bytes reserve,Bytes budget) const{
        if(!accepted || !v.complete || !v.valid || !align || (align&(align-1)) ||
           need>budget || need>v.free || reserve>v.free-need || need>v.largest)return false;
        return align<=unit || align-unit<=v.largest-need;
    }
};
inline std::mutex lock;
inline View published;
inline void publish(const View &v){std::lock_guard<std::mutex> g(lock);published=v;}
inline View read(){std::lock_guard<std::mutex> g(lock);return published;}
}
