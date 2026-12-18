// SPDX-License-Identifier: MIT
#pragma once
#include "ps5lm-v13.h"
#include <string>

namespace bench2 {
using ps5lm13::U;
struct Scope {
    U nonce=0, deadline=0;
    bool trace=false;
};
// The marker is a per-request random number, never a path, session ID or text.
// A duration is relative to request admission (no PC / console clock offset).
template<class H> Scope parse(const H &headers,U now){
    Scope b{};
    for(const auto &h:headers){
        std::string key(h.first);
        if(key.size()!=14)continue;
        for(auto &c:key)if(c>='A' && c<='Z')c+='a'-'A';
        if(key!="x-ps5lm-qbench")continue;
        const std::string v(h.second);
        if(b.nonce || v.size()<18 || v.size()>23 || v[16]!=':')return {};
        for(int i=0;i<16;i++){
            char c=v[i];
            if(c>='0'&&c<='9')b.nonce=b.nonce*16+(c-'0');
            else if(c>='a'&&c<='f')b.nonce=b.nonce*16+(c-'a'+10);
            else return {};
        }
        if(!b.nonce)return {};
        if(v.substr(17)=="trace"){b.trace=true;continue;}
        U ms=0;
        for(size_t i=17;i<v.size();++i){
            if(v[i]<'0'||v[i]>'9')return {};
            ms=ms*10+(v[i]-'0');
        }
        if(ms>360000)return {};
        b.deadline=ms?now+ms*1000:0;
    }
    return b;
}
struct Live {
    int task=-1;
    Scope scope{};
    const void *target=nullptr;
    unsigned samples=0;
    U prefix=1469598103934665603ULL;
};
inline thread_local Live live;
inline void begin(int id,Scope scope,bool single,const void *target=nullptr){
    live={};
    if(!single || !scope.nonce)return;
    live.task=id;live.scope=scope;live.target=target;
    ps5lm13::log("bench2 task=%d marker=%016llx trace=%d",id,scope.nonce,int(scope.trace));
}
inline void end(int id){if(live.task==id)live={};}
// Protect the time to emit the answer even after a slow prefill. Only a
// marked Q10 task whose sampler is still inside reasoning can be advanced.
inline bool due(int task,U now){
    return task==live.task && live.scope.deadline && now+52000000ULL>=live.scope.deadline;
}
// Probe reads the existing target candidates only. Never request a logits
// transfer, change the array or apply a sampler a second time.
template<class A> inline void probe(const A &a,int row) {
    if(!live.scope.trace || live.task<0 || live.samples>=512 || a.size<2 || !a.data)return;
    int x=-1,y=-1;
    for(size_t i=0;i<a.size;i++){
        if(x<0 || a.data[i].logit>a.data[x].logit){y=x;x=int(i);}
        else if(y<0 || a.data[i].logit>a.data[y].logit)y=int(i);
    }
    ++live.samples;
    ps5lm13::log("greedy2 task=%d sample=%u row=%d n=%zu top1_prefix=%016llx first=%d second=%d margin=%.9g",
        live.task,live.samples,row,size_t(a.size),live.prefix,int(a.data[x].id),int(a.data[y].id),
        double(a.data[x].logit)-double(a.data[y].logit));
    live.prefix=(live.prefix^unsigned(a.data[x].id))*1099511628211ULL;
}
}
