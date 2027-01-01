// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <mutex>
#include <string>
#include <vector>
#include <chrono>
#include <algorithm>
#include <cstdint>
#include "../../vendor/nlohmann/json.hpp"

// One object for the static native title and its server. No HTTP callback
// owns a Profile or a pointer to a title stack frame. All times are us.
namespace sd2 {
using std::string;
using U=unsigned long long;
using J=nlohmann::json;
inline U now(){return U(std::chrono::duration_cast<std::chrono::microseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());}
inline bool hex(const string&s,size_t n){
    return s.size()==n && s.find_first_not_of("0123456789abcdef")==string::npos;
}
inline std::vector<string> fields(const string&s){
    std::vector<string> v;
    for(size_t a=0;;){
        auto b=s.find('|',a);v.push_back(s.substr(a,b-a));
        if(b==string::npos)return v;
        a=b+1;
    }
}
inline bool grammar(const string&s){
    return s.size()>=134 && s.size()<=1529 && !s.compare(0,4,"L01|") &&
        s[s.size()-129]=='|' && hex(s.substr(s.size()-128),128) &&
        s.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._,=|-")==string::npos;
}
inline thread_local string permit;
struct Denied {};
struct Bus {
    std::recursive_mutex mu;
    using Guard=std::lock_guard<std::recursive_mutex>;
    bool enabled=false,ready=false,finalized=false;
    string boot,phase="open",epoch,run,owner="-",step="0",base,active,package,ticket,binding,source;
    string nonce,purpose,action,wire,last_id,last_op,outcome,proof,png,receipt,request,body_sha;
    U stamp=0,deadline=0,until=0;
    int task=-1;
    unsigned queued=0,saving=0,inflight=0;
    string (*fresh)()=nullptr;
    string (*hash)(const string&)=nullptr;
    string (*storage)()=nullptr;
    bool (*verify)(const string&)=nullptr;
    bool locked()const{return phase!="open" || !wire.empty();}
    bool blocked(){Guard g(mu);return locked();}
    static constexpr U nonce_life=20000000;
    static U end_at(U start,U ttl){
        return ttl && start<=~U(0)-ttl ? start+ttl : 0;
    }
    // Sample the clock under mu, after the last expensive check. Expiry is
    // exclusive, including the challenge boundary advertised to Desktop.
    bool window(U t)const{
        if(phase=="ready_locked" || phase=="confirmed" || phase=="reserved" || phase=="rollback_pending")
            return deadline && until && t<deadline && t<until;
        return (!deadline || t<deadline) && (!until || t<until);
    }
    bool live(U t)const{
        return window(t) && !nonce.empty() && stamp && t>=stamp && t<end_at(stamp,nonce_life);
    }
    void change_at(const string& value,U ttl,U t){
        until=end_at(t,ttl);
        phase=ttl && !until ? "recovery_hold" : value;
        nonce.clear();stamp=0;
        purpose=phase=="ready_locked"?"confirm":phase=="confirmed"?"request":
            phase=="rollback_pending"?"restore":phase=="open"?(step=="0"?"preview":"arm"):"";
    }
    void change(const string& value,U ttl=0){change_at(value,ttl,now());}
    void challenge(){
        if(!ready || !enabled || purpose.empty() || !wire.empty())return;
        const auto t=now();
        if(live(t))return;
        nonce.clear();stamp=0;
        if(!window(t) || !end_at(t,nonce_life))return;
        auto value=fresh();
        const auto issued=now();
        if(!hex(value,32) || !issued || !window(issued) || !end_at(issued,nonce_life))return;
        nonce=value;stamp=issued;
    }
    J status(){
        Guard g(mu);
        if(ready && boot.empty() && storage){
            boot=storage();
            if(!hex(boot,64))ready=false;
        }
        challenge();
        return J{{"phase",phase},{"boot_hash",boot},{"observed_us",std::to_string(now())},{"epoch",epoch},{"run",run},{"source_run",source},
            {"owner",owner},{"step",step},{"ticket",ticket},{"binding",binding},
            {"base_hash",base},{"active_hash",active},{"package_hash",package},
            {"deadline_us",std::to_string(deadline)},{"proof",proof},{"ready",ready&&enabled},
            {"challenge",{{"nonce",nonce},{"purpose",purpose},{"stamp",std::to_string(stamp)},
                          {"expires",std::to_string(stamp?end_at(stamp,nonce_life):0)}}},
            {"accepted",{{"request_id",request},{"body_sha",body_sha},{"phase",phase}}},
            {"last_control",{{"nonce",last_id},{"action",last_op},{"outcome",outcome}}},
            {"rollback_requested",phase=="rollback_pending" || phase=="rolling_back"},
            {"blocked",phase=="recovery_hold"}};
    }
    template<class T> void props(T& j){
        Guard g(mu);
        if(enabled){j["sd2_control_epoch"]=epoch;j["sd2_control_run"]=run;}
    }
    // Caller has already applied ordinary origin, state and API-key policy.
    int route(const string&m,const string&p,bool upgrade,bool proofHeader){
        Guard g(mu);
        if(!locked() && !proofHeader)return 0;
        if(upgrade)return 423;
        if(m=="GET" && (p=="/health" || p=="/props" || p=="/metrics" || p=="/slots" || p=="/sd2/status"))return 0;
        if(m=="POST" && p.rfind("/sd2/",0)==0)return 0;
        if(m=="POST" && p=="/v1/chat/completions" && proofHeader && phase=="confirmed")return 0;
        return 423;
    }
    int submit(const string& op,const string& raw){
        if(raw.size()>1531)return 413;
        if(raw.empty() || raw.back()!='\n')return 400;
        const auto packet=raw.substr(0,raw.size()-1);
        if(!grammar(packet))return 400;
        Guard g(mu);
        if(!enabled || !ready || !hex(boot,64))return 423;
        if(!verify(packet))return 403;
        const auto f=fields(packet);
        const size_t ix=op=="confirm"?9:op=="arm"?3:2;
        if(f.size()<=ix || !hex(f[ix],32))return 400;
        if(!wire.empty() || nonce.empty() || f[ix]!=nonce)return 409;
        if(op!=purpose || queued || saving || inflight)return 423;
        if(op=="confirm"){
            if(phase!="ready_locked" || f.size()!=16 || f[1]!="sd-back-v2" || f[2]!=ticket || f[3]!=binding ||
               !hex(f[4],64) || !hex(f[5],64) || f[6]!=owner || f[7]!=source || f[8]!=run ||
               f[10]!=std::to_string(stamp) || f[11]!=std::to_string(deadline) ||
               f[12]!=base || f[13]!=active || f[14]!=package)return 409;
        }else if(op=="arm"){
            if(f.size()!=15 || f[11]!=boot || f[12]!=package || f[13]!=epoch || f[1]!="sd-arm-v2" || f[2]!=run || f[4]!=std::to_string(stamp) ||
               f[5]!=owner || f[6]!=step || f[7]!=std::to_string(deadline) ||
               f[8]!=base || f[9]!=active || !hex(f[10],64))return 409;
        }else if(f.size()!=9 || f[1]!=run || f[3]!=std::to_string(stamp) || f[4]!=base ||
                 (op=="restore" && (f[5]!=owner || f[7]!="restore=0.-")) ||
                 (op=="preview" && f[7].rfind("preview=",0)))return 409;
        if(!live(now()))return 409;
        last_id=nonce;last_op=action=op;outcome="pending";wire=packet;
        return 202;
    }
    // Called with mu on the title thread, never the network thread.
    void finish(bool ok){
        outcome=ok?"accepted":"denied";wire.clear();nonce.clear();action.clear();
    }
    int reserve(const string& token,const string& body,const string& image){
        Guard g(mu);
        if(phase!="confirmed" || !request.empty() || !permit.empty())return 409;
        if(!grammar(token) || !verify(token))return 403;
        const auto f=fields(token);
        if(f.size()!=12 || f[1]!="sd-request-v2" || f[2]!=ticket || f[3]!=binding ||
           f[4]!=png || f[5]!=receipt || f[6]!=owner || f[7]!=run || f[8]!=nonce ||
           !hex(nonce,32) || !hex(f[9],32) || f[10]!=hash(body) || hash(image)!=png ||
           queued || saving)return 409;
        const auto t=now();
        if(!live(t) || !end_at(t,nonce_life))return 409;
        request=permit=f[9];body_sha=f[10];change_at("reserved",nonce_life,t);
        return 0;
    }
    void hold(){change("recovery_hold");}
    bool enqueue(size_t count,bool single,int id){
        Guard g(mu);
        if(!count)return true;
        if(locked()){
            if(phase!="reserved" || permit.empty() || permit!=request || !single || count!=1 ||
               task!=-1 || id<0 || !window(now()))return false;
            task=id;permit.clear();
        }
        queued+=unsigned(count);
        return true;
    }
    void done(){Guard g(mu);if(queued)--queued;}
    bool refuse_defer(int id){
        Guard g(mu);
        if((phase!="running" && phase!="recovery_hold") || task!=id)return false;
        hold();return true;
    }
    bool begin(int id){
        Guard g(mu);
        if(!locked())return true;
        if(phase!="reserved" || id!=task || !window(now()))return false;
        change("running");return true;
    }
    void error(int id){
        Guard g(mu);
        if(task==id && (phase=="running" || phase=="reserved"))hold();
    }
    void final(int id){Guard g(mu);if(phase=="running" && task==id)finalized=true;}
    void release(int id,bool aborted){
        Guard g(mu);
        if(phase=="running" && id==task){
            if(aborted || !finalized)hold();else change("save_pending",180000000);
        }
    }
    void saved(bool ok){
        Guard g(mu);
        if(phase=="save_pending"){
            if(ok)change("rollback_pending",120000000);else hold();
        }
    }
};
inline Bus bus;
// An earlier ordinary handler (including a WebSocket) must not straddle
// the transition to locked mode. Queue accounting outlives the HTTP callback.
struct Foreign {
    bool counted=false;
    bool enter(bool ordinary){
        if(!ordinary)return true;
        Bus::Guard g(bus.mu);
        if(bus.locked())return false;
        ++bus.inflight;counted=true;return true;
    }
    ~Foreign(){if(counted){Bus::Guard g(bus.mu);--bus.inflight;}}
};
struct Scope {
    bool signed_call=false;
    ~Scope(){
        if(!signed_call)return;
        Bus::Guard g(bus.mu);
        permit.clear();
        if(bus.phase=="reserved" && bus.task<0)bus.hold();
    }
};
struct Saving {
    Saving(){Bus::Guard g(bus.mu);++bus.saving;}
    ~Saving(){Bus::Guard g(bus.mu);--bus.saving;}
};
} // namespace sd2
