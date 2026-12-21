// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <array>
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
    std::string sha,path,label,reason;
    uint64_t bytes=0;
    int pairs=0;
    bool draft=false,split=false,control=false;
};
inline std::vector<Module> modules;
inline std::string catalog,defaults;
constexpr size_t max_modules=256;
inline const char hex[]="0123456789abcdef";
inline int get(const std::string &s,size_t i){
    auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    return digit(s.at(2*i+1))*16+digit(s.at(2*i+2));
}
inline void set(std::string &s,size_t i,int n){
    s.at(2*i+1)=hex[n/16];s.at(2*i+2)=hex[n%16];
}
inline bool valid(const std::string &s){
    if(s.size()!=1+2*modules.size() || (s[0]<'0'||s[0]>'3') ||
       s.find_first_not_of(hex)!=std::string::npos)return false;
    unsigned drafts=0;
    for(size_t i=0;i<modules.size();++i){
        const auto &m=modules[i];const int n=get(s,i);
        if(!n)continue;
        if(!m.reason.empty()||n>100||(m.draft&&(n!=1||++drafts>1)))return false;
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
        custom|=!row.draft||(!row.control&&m.at("--spec-type")=="draft-dflash2");
    }
    return !custom || (m.at("-np")=="1" && m.at("PS5LM_PAIR_FINAL")!="index244");
}
struct Trial {
    bool test=false,separate=false;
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
            id+=":"+m.sha+"="+std::to_string(n);
            if(m.draft){test=!m.control;continue;}
            separate|=m.split;
            adapters.emplace_back(m.path,float(n)/100.0f);
            pairs+=m.pairs;
        }
        test=test||separate||!adapters.empty()||s[0]>='2';
        return true;
    }
    template<class P> bool prepare(P &p)const{
        if(!test)return true;
        if(root.empty()||!p.slot_park_path.empty()||p.n_parallel!=1||
           !p.lora_adapters.empty()||p.lora_init_without_apply)return false;
        if(!p.cache_disk_dir.empty())p.cache_disk_dir=root+"/kv/";
        if(!p.sys_cache_dir.empty())p.sys_cache_dir=root+"/sys/";
        if(!p.slot_save_path.empty())p.slot_save_path=root+"/slots/";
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
inline bool split(){return trial.separate;}
inline std::string selected;
#include "draft.inc"
}
