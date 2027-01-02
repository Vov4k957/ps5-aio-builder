// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "ps5lm-expert244.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <utility>
#include <vector>
namespace ltrial {
// Only the app's read-only package scanner supplies paths. Neither a saved
// profile nor a request can supply one. Freeze the inventory before startup.
struct Module {
    std::string id,path,label,reason,metadata;
    bool pack_id=false;
    // Draft source selection is independent of speculative depth and masking.
    std::string tap,origin,causal;
    uint64_t bytes=0;
    int pairs=0;
    bool draft=false,split=false,control=false,spine=false;
};
inline std::vector<Module> modules;
inline std::string catalog,defaults;
constexpr size_t max_modules=256;
constexpr int max_lora_pct=200;
static_assert(max_lora_pct<=255,"LoRA weight must fit in the module byte");
// Only the dashboard uses the grid. Saved mixes and Link can use every percent.
constexpr int lora_step(int weight,int direction,int step,bool confirm){
    if(confirm && weight==max_lora_pct)return 0;
    if(confirm)step=25;
    if(!confirm && direction<0)return weight>0?(weight-1)/step*step:0;
    return std::min(max_lora_pct,(weight/step+1)*step);
}
inline const char hex[]="0123456789abcdef";
inline int get(const std::string &s,size_t i){
    auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    return digit(s.at(2*i+1))*16+digit(s.at(2*i+2));
}
inline void set(std::string &s,size_t i,int n){
    s.at(2*i+1)=hex[n/16];s.at(2*i+2)=hex[n%16];
}
// Per-module byte. Draft: 0 off, 1 automatic, 2 attn_mix, 3 hc_mean.
// Adapter: 0 off, 100 is unit scale. Larger percentages amplify the adapter.
inline const char *mode(int code){
    return code==3?"hc_mean":code==2?"attn_mix":code==1?"auto":"off";
}
inline const char *source(const Module &m,int code){
    return code==1?m.tap.c_str():mode(code);
}
inline bool valid(const std::string &s){
    if(s.size()!=1+2*modules.size() || (s[0]<'0'||s[0]>'3') ||
       s.find_first_not_of(hex)!=std::string::npos)return false;
    unsigned drafts=0;
    for(size_t i=0;i<modules.size();++i){
        const auto &m=modules[i];const int n=get(s,i);
        if(!n)continue;
        if((m.spine&&n!=1)||!m.reason.empty())return false;
        if(m.draft){
            if(n>3||++drafts>1)return false;
        }else if(n>max_lora_pct)return false;
        // A deliberate mismatch with a declared tap is diagnostic-only.
        if(m.draft&&n>1&&m.origin!="default"&&m.tap!=mode(n)&&s[0]<'2')return false;
    }
    return true;
}
inline std::string draft(const std::string &s){
    if(valid(s))for(size_t i=0;i<modules.size();++i)
        if(modules[i].draft&&get(s,i))return modules[i].path;
    return {};
}
template<class Map> bool compatible(const std::string &s,const Map &m){
    if(!valid(s))return false;
    if(m.at("--spec-type")=="draft-dflash2"&&draft(s).empty())return false;
    bool custom=s[0]!='0';
    for(size_t i=0;i<modules.size();++i)if(get(s,i)){
        const auto &row=modules[i];
        if(row.spine&&m.at("--spec-type")=="draft-dflash2"&&(m.at("-fa")=="off"||
           m.at("PS5LM_KPOOL")!="on"))return false;
        custom|=!row.draft||((!row.control||get(s,i)!=1)&&m.at("--spec-type")=="draft-dflash2");
    }
    return !custom || (m.at("-np")=="1" && m.at("PS5LM_PAIR_FINAL")!="index244");
}
inline constexpr char pi_xhigh_sha[]="5ae69d13c949e99c70db637a5889a35a8f29e5ad0b3234e1ff37852f9100d8ff";
inline constexpr char agention_q4km_sha[]="a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d";

// Only for first use or a catalog reset. An explicit saved zero remains zero.
template<class Map> std::string startup_weights(Map &menu){
    auto weights=defaults;
    size_t pi=modules.size(),agent=modules.size();
    for(size_t i=0;i<modules.size();++i){
        const auto &m=modules[i];
        if(!m.reason.empty())continue;
        if(!m.draft && m.pack_id && m.id==pi_xhigh_sha)pi=i;
        if(m.draft && !m.spine && m.pack_id && m.id==agention_q4km_sha)agent=i;
    }
    if(pi<modules.size()){
        set(weights,pi,100);
        if(agent<modules.size() && menu.at("--spec-type")=="draft-dflash2"){
            for(size_t i=0;i<modules.size();++i)
                if(modules[i].draft)set(weights,i,i==agent?1:0);
        }
    }
    if(draft(weights).empty())menu.at("--spec-type")="none";
    if(compatible(weights,menu))return weights;
    // Keep the existing slot count and pairing policy if custom modules are unavailable.
    if(compatible(defaults,menu))return defaults;
    menu.at("--spec-type")="none";
    return std::string(defaults.size(),'0');
}
struct Trial {
    bool test=false,separate=false,mean=false,spine=false;
    // Independent policies: slot transport never enables prefetch or live I/O overlap.
    bool persistent_agent=false,warm_prefix=false,slot_stream_eligible=false;
    bool saved_dflash=false;
    // Legacy graph selector. A package ID is not evidence of a Full read.
    std::string draft_id,draft_sha,tap_mode,origin,causal;
    int pairs=0;
    std::string root,id;
    std::vector<std::pair<std::string,float>> adapters;
    bool select(const std::string &s,bool enabled){
        if(!valid(s))return false;
        separate=(s[0]-'0')&1;
        id=separate?"split":"normal";
        for(size_t i=0;i<modules.size();++i){
            const auto &m=modules[i];const int n=get(s,i);
            if(!n||(m.draft&&!enabled))continue;
            id+=":"+m.id+"="+std::to_string(n);
            if(m.draft){
                spine=m.spine;draft_id=m.id;draft_sha=m.pack_id?m.id:"metadata:"+m.id;tap_mode=mode(n);origin=m.origin;causal=m.causal;
                mean=n==3||(n==1&&m.tap=="hc_mean");
                test=!m.control||n!=1||mean;
                id+=":tap="+std::string(source(m,n))+":causal="+causal;
                continue;
            }
            separate|=m.split;
            adapters.emplace_back(m.path,float(n)/100.0f);
            pairs+=m.pairs;
        }
        test=test||separate||!adapters.empty()||s[0]>='2';
        return true;
    }
    bool prefix_adapters(const std::string &s)const{
        if(adapters.empty())return true;
        if(adapters.size()!=1 || pairs!=40)return false;
        for(size_t i=0;i<modules.size();++i){
            const auto &m=modules[i];
            if(!m.draft && m.pack_id && m.id==pi_xhigh_sha && m.path==adapters.front().first){
                const int pct=get(s,i);
                const float scale=adapters.front().second;
                return (pct==50 && scale==0.5f) || (pct==100 && scale==1.0f);
            }
        }
        return false;
    }
    // Resolve the runtime parameters and the Ready snapshot identically.
    // The menu keeps its original values for signatures and future loads.
    void storage(std::string &kv,std::string &sys,std::string &slots)const{
        if(!test||root.empty())return;
        if(!kv.empty()&&kv!="off")kv=root+"/kv/";
        if(!sys.empty()&&sys!="off")sys=root+"/sys/";
        if(!slots.empty()&&slots!="off")slots=root+"/slots/";
    }
    template<class P> bool prepare(P &p)const{
        if(!test)return true;
        if(root.empty()||!p.slot_park_path.empty()||p.n_parallel!=1||
           !p.lora_adapters.empty()||p.lora_init_without_apply)return false;
        storage(p.cache_disk_dir,p.sys_cache_dir,p.slot_save_path);
        for(const auto &a:adapters)p.lora_adapters.push_back({a.first,a.second,"","",nullptr});
        return true;
    }
    template<class List> bool valid_list(const List &v)const{
        if(v.size()!=adapters.size())return false;
        for(size_t i=0;i<v.size();i++)
            if(!v[i].ptr||v[i].path!=adapters[i].first||v[i].scale!=adapters[i].second)return false;
        return true;
    }
    template<class L> bool same(const L&a,const L&b)const{
        if(!valid_list(a)||!valid_list(b))return false;
        for(size_t i=0;i<a.size();i++)if(a[i].ptr!=b[i].ptr)return false;
        return true;
    }
};
inline Trial trial;
// A hint for filesystem read-ahead, never a KV hit or a source of tokens.
// Publish copies only, after the scheduler has checked the model fingerprint
// and enforced its quota. No server cache object escapes to the UI thread.
struct PrefixFiles244 {
    struct Part { std::string path; uint64_t bytes=0; };
    std::array<Part,3> parts{};
    size_t tokens=0;
    static constexpr uint64_t limit=256ull<<20;
    bool valid(const std::string &root)const {
        if(!tokens || !parts[0].bytes || !parts[1].bytes)return false;
        const std::string dir=root+"/sys/";
        uint64_t left=limit;
        for(const auto &p:parts){
            if(!p.bytes)continue;
            if(p.bytes>left || p.path.compare(0,dir.size(),dir)!=0 ||
               p.path.size()<=dir.size() || p.path.find('/',dir.size())!=std::string::npos ||
               p.path.find("..")!=std::string::npos || p.path.find('\0')!=std::string::npos)return false;
            left-=p.bytes;
        }
        return true;
    }
};
struct PrefixHint244 {
    std::mutex lock;
    PrefixFiles244 latest;
    std::atomic<bool> armed{false},started{false};
    // Read-ahead is advisory. Only the engine can attest to consumed tokens.
    std::atomic<uint64_t> warm_tokens{0};
    std::atomic<const char *> warm_status{"off"};
    template<class Entries> void remember(const Entries &entries){
        if(!trial.warm_prefix)return;
        PrefixFiles244 best;
        uint64_t last=0;
        for(const auto &e:entries){
            if(e.anchor || !e.size_seq || !e.size_dft || e.use_seq<last)continue;
            PrefixFiles244 next;
            next.tokens=e.tokens.size();
            next.parts[0]={e.path_seq,e.size_seq};
            next.parts[1]={e.path_dft,e.size_dft};
            next.parts[2]={e.path_spec,e.size_spec};
            if(!next.valid(trial.root))continue;
            best=std::move(next);
            last=e.use_seq;
        }
        std::lock_guard<std::mutex> guard(lock);
        latest=std::move(best);
    }
    PrefixFiles244 snapshot(){
        std::lock_guard<std::mutex> guard(lock);
        return latest;
    }
};
inline PrefixHint244 prefix_hint;

// One active sequence on the decode worker. No prompt content in the evidence.
struct SpineStats {
    unsigned rounds=0,offered=0,commits=0,kept=0,skips=0,failed=0,first=0,partial=0,full=0;
    unsigned long long us=0;
    int pending=0;
};
inline SpineStats spine_stats;
// Record the source assigned to each target input during speculative init.
inline std::atomic<uint32_t> captured_mix{0},captured_mean{0};
inline void capture(uint32_t layer,bool mix){
    if(layer>=20&&layer<=36&&(layer-20)%4==0)
        (mix?captured_mix:captured_mean).fetch_or(1u<<((layer-20)/4),std::memory_order_relaxed);
}

inline bool split(){return trial.separate;}
inline std::string selected;
#include "draft.inc"
}
