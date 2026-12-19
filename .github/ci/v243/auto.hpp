// The menu keeps the request. Only the resolved copy enters argv, environment and cache keys.
#pragma once
#include "profile11.hpp"
#include <sstream>
namespace profile11 {
inline constexpr const char *joint24[]={
    "--checkpoint-min-step","-ub","--moe-cache-mib","--spec-draft-n-max",
    "PS5LM_APR236","PS5LM_CACHE236","PS5LM_QSA2","PS5LM_PREFILL2",
    "PS5LM_PREFETCH_FINAL","PS5LM_PAIR_FINAL"
};
inline bool joint_key24(const std::string &key){
    for(auto k:joint24)if(key==k)return true;
    return false;
}
struct Plan24 { Map live,why; };
inline Plan24 resolve24(const Map &menu){
    Plan24 p{menu,{}};
    // First release: predict against the measured baseline. No unsafe in-flight
    // graph changes or automatic promotion from one fast answer.
    const auto set=[&](const char *k,const std::string&v,const char *why){
        if(menu.at(k)=="auto"){p.live[k]=v;p.why[k]=why;}
    };
    const bool paired=menu.at("--spec-type")=="draft-dflash2";
    const bool moe=menu.at("--moe-stream")=="on";
    const bool disk=menu.at("--cache-disk")!="off";
    const bool group=menu.at("-ctk")=="q8_0" && menu.at("-ctv")=="q4_0" &&
        menu.at("-fa")!="off" && menu.at("PS5LM_KPOOL")=="on";
    const bool one=menu.at("-np")=="1";
    const int batch=std::atoi(menu.at("-b").c_str());
    set("-ub",batch>0&&batch<256?menu.at("-b"):"256","batch_reserve");
    set("--checkpoint-min-step",paired&&disk&&one?"1024":"2048",paired&&disk&&one?"paired":"periodic");
    set("--moe-cache-mib","7680",moe?"verified_ceiling":"inactive");
    set("--spec-draft-n-max","3",paired?"no_repeatable_gain":"inactive");
    set("PS5LM_APR236","expert",moe?"demand_first":"inactive");
    set("PS5LM_CACHE236","base",moe?"no_repeatable_gain":"inactive");
    set("PS5LM_QSA2",group?"8":"base",group?"tested_kv":"layout");
    const bool grouped=group&&p.live.at("PS5LM_QSA2")!="dense"&&std::atoi(p.live.at("-ub").c_str())>8;
    set("PS5LM_PREFILL2",grouped?"group":"base",grouped?"tested_kv":"layout");
    set("PS5LM_PREFETCH_FINAL",moe&&p.live.at("PS5LM_APR236")!="off"?"base":"off","apr_budget");
    set("PS5LM_PAIR_FINAL","base",paired&&one&&disk?"keep_pair":"inactive");
    return p;
}
inline Map ui24(bool sound,bool tools,bool intro,unsigned gib,bool report){
    return {{"@sounds",sound?"1":"0"},{"@tools",tools?"1":"0"},{"@introspect",intro?"1":"0"},
        {"@scratch_limit_gib",std::to_string(gib)},{"@report_kernel_log",report?"1":"0"}};
}
inline const Map &choices24(){
    static const auto list=[](){
        Map m=ui24(false,false,false,2,false);
        for(auto &x:m)x.second=x.first=="@scratch_limit_gib"?"1 2 5 10 20":"0 1";
        for(auto &e:entries)m.emplace(e.key,e.choices);
        return m;
    }();
    return list;
}
inline bool valid_ui24(const Map &m){
    if(m.size()!=choices24().size()-count)return false;
    for(const auto &[k,v]:m){
        if(k.empty()||k[0]!='@'||!choices24().count(k))return false;
        std::istringstream s(choices24().at(k));std::string x;bool found=false;
        while(s>>x)if(v==x)found=true;
        if(!found)return false;
    }
    return true;
}
template<class T> Map read_ui24(const T &s){
    return ui24(s.sounds,s.tools,s.introspect,s.scratch_limit_gib,s.report_kernel_log);
}
template<class T> void apply_ui24(T &s,const Map&m){
    if(!valid_ui24(m))return;
    s.sounds=m.at("@sounds")=="1";s.tools=m.at("@tools")=="1";
    s.introspect=m.at("@introspect")=="1";s.report_kernel_log=m.at("@report_kernel_log")=="1";
    s.scratch_limit_gib=std::atoi(m.at("@scratch_limit_gib").c_str());
}
}
