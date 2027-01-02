// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <mutex>
#include <atomic>
#include <string>
#include <vector>
#include <chrono>
#include <algorithm>
#include <cstdint>
#include "../../vendor/nlohmann/json.hpp"
#include "ps5lm-menu6.hpp"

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
// Private to the LM title. Only a boot-local Store can introduce these
// fields on a new run. A file by itself is never a resume capability.
struct BaseKV {
    string id,sid,owner,mode,run,guard,empty,base,package,boot,epoch;
    string save,release,image,enter,challenge,vision;
    string result,error,restored_guard,restored_run;
    J info=J::object(),loaded=J::object();
    static string dots(string g){std::replace(g.begin(),g.end(),':','.');return g;}
    bool owns(const string& actual,const string& current,const string& live_run)const{
        return hex(sid,64) && sid==actual && run==live_run && dots(current)==guard &&
               guard.rfind(run+".",0)==0;
    }
    bool valid()const{
        return hex(id,32) && hex(sid,64) && hex(owner,32) && hex(epoch,32) &&
            (mode=="web" || mode=="k1") && !run.empty() && guard.rfind(run+".",0)==0 &&
            hex(base,128) && hex(package,128) && hex(boot,64);
    }
    string seal()const{
        return "BK1|"+id+"|"+sid+"|"+owner+"|"+mode+"|"+run+"|"+guard+"|"+empty+"|"+
            base+"|"+package+"|"+boot+"|"+epoch+"|"+save+"|"+release+"|"+image+"|"+
            enter+"|"+challenge+"|"+vision;
    }
    bool unpack(const string& data){
        auto f=fields(data);
        if(f.size()!=18 || f[0]!="BK1")return false;
        id=f[1];sid=f[2];owner=f[3];mode=f[4];run=f[5];guard=f[6];empty=f[7];
        base=f[8];package=f[9];boot=f[10];epoch=f[11];save=f[12];release=f[13];image=f[14];
        enter=f[15];challenge=f[16];vision=f[17];
        return valid() && hex(save,64) && hex(release,64) && hex(image,64) &&
            hex(enter,64) && hex(challenge,32) && (mode=="web"?vision=="-":hex(vision,128)) &&
            empty.rfind(run+".-1.0.0.",0)==0;
    }
    J confirmation()const{
        return J{{"id",id},{"release_sha",release},{"empty_guard",empty},{"state","released"}};
    }
    bool match_save(const std::vector<string>& f)const{
        return f.size()==15 && f[1]=="sd-kv-save-v1" && f[2]==run && f[5]==epoch &&
            f[6]==boot && f[7]==package && f[8]==base && f[9]==sid && f[10]=="0" &&
            f[11]==guard && f[12]==owner && f[13]==mode;
    }
    bool match_control(const std::vector<string>& f,const string& op)const{
        return f.size()==14 && f[1]=="sd-"+op+"-v1" && f[2]==run && f[5]==id &&
            f[6]==save && f[7]==sid && f[8]=="0" && f[9]==guard && f[10]==owner &&
            f[11]==mode && f[12]==(op=="kv-release" || release.empty()?"-":release);
    }
    J status(string (*hash)(const string&))const{
        if(id.empty())return J{{"state","none"},{"error",error}};
        return J{{"state",result},{"error",error},{"id",id},{"source_run",run},{"owner",owner},
            {"sid_proof",hash(id+"|"+sid)},{"slot",0},{"guard",guard},{"empty_guard",empty},
            {"mode",mode},{"base_hash",base},{"package_hash",package},{"image",info},
            {"save_sha",save},{"release_sha",release},{"image_sha",image},{"enter_sha",enter},
            {"restored_guard",restored_guard},{"restored_run",restored_run}};
    }
};
struct Bus {
    std::recursive_mutex mu;
    using Guard=std::lock_guard<std::recursive_mutex>;
    bool enabled=false,ready=false,finalized=false;
    string boot,phase="open",epoch,run,owner="-",step="0",base,active,package,ticket,binding,source;
    string editor_args,editor_stamp;
    string nonce,purpose,action,wire,last_id,last_op,outcome,proof,png,receipt,request,body_sha;
    U stamp=0,deadline=0,until=0;
    int task=-1;
    unsigned queued=0,saving=0,inflight=0;
    bool touched=false; // Never reset by save, release or import.
    BaseKV kv;
    std::atomic<bool> kv_work{false};
    string kv_packet,kv_salt;
    bool kv_pending=false,asleep=false;
    bool allow_sleep(){
        Guard lock(mu);
        if(enabled && locked())return false;
        asleep=true;return true;
    }
    void awake(){Guard lock(mu);asleep=false;}
    void handoff_failed(){
        // The source BASE is still here. If its server is running the
        // title will recheck idle, reservation and the released guard.
        if(kv_pending && kv.run==run && step=="0" && owner=="-" && kv.result=="away"){
            deadline=0;kv.error="handoff_failed";change("kv_wait");
        }else hold();
    }
    void schedule(const string& state,const string& packet={}){
        kv_packet=packet;change(state);kv_work.store(true);
    }
    bool kv_busy(){Guard g(mu);return phase.rfind("kv_",0)==0 || action.rfind("kv-",0)==0;}
    string (*fresh)()=nullptr;
    string (*hash)(const string&)=nullptr;
    string (*storage)()=nullptr;
    bool (*verify)(const string&)=nullptr;
    bool locked()const{return phase!="open" || !wire.empty() || kv_pending;}
    bool blocked(){Guard g(mu);return locked();}
    menu6::Visit visit6;
    J package6,profile6,launch6,task6,slot6,memory6,active6,task_memory6,tap6,layers6,budget6;
    string mount6,settings6,read_nonce6,session6;
    string admission_nonce6,install_snapshot6;
    // Observed only after identity22 has finalized the real ordinary key.
    // A per-process salt, Full or a missing observation never authorizes erase.
    using Generation6=U(*)();
    U generation6=0;
    Generation6 current_generation6=nullptr;
    void observe_generation6(U generation,Generation6 read){
        Guard g(mu);
        generation6=generation;
        current_generation6=read;
    }
    bool portable6()const{
        return generation6 && current_generation6 && current_generation6()==generation6;
    }
    // Recheck the signed observation before accepting entry, and again on
    // the title thread. Never gate an abort, restore or return on this.
    bool same_install6()const{
        if(!hex(install_snapshot6,64) || !mounted6())return false;
        J a={{"mount_current",true},{"engine","lm"},{"settings_sha256",settings6},
             {"pending_clear",true},{"profile_writes_idle",true}};
        return menu6::admission::inspect(a,package6,hash)==install_snapshot6;
    }
    U read_until6=0,tasks6=0;
    bool returned6=false,retained6=false,clean6=false,model6=false;
    bool pending6()const{
        return !wire.empty() || kv_work.load() || phase=="rolling_back" || phase=="recovery_hold" ||
            phase=="editor_pending" || phase=="editor_leaving" || phase=="kv_wait" ||
            phase=="kv_saving" || phase=="kv_releasing" || phase=="kv_restoring" || phase=="kv_checking";
    }
    bool mounted6()const{
        return hash && !mount6.empty() && menu6::current(mount6,package6,hash);
    }
    bool retained_file6(){
        if(!returned6 || !hex(visit6.id,64) || !hex(visit6.sha,64))return false;
        auto data=menu6::retained(visit6.id);
        return data.size()>=24 && data.compare(0,8,"\x89PNG\r\n\x1a\n",8)==0 &&
            std::to_string(data.size())==visit6.bytes && hash(data)==visit6.sha;
    }
    void sample6(U pool,U free,U largest,bool complete,bool valid,int id){
        Guard lock(mu);
        if(!enabled)return;
        auto add=[&](J& m){
            if(!m.is_object())m={{"source","pool23"},{"samples",0},{"frequency_hz",nullptr},
                                 {"min_free_B",nullptr},{"min_largest_B",nullptr}};
            m["observed_us"]=now();m["complete"]=complete;m["valid"]=valid;
            if(!valid || !complete)return;
            m["samples"]=m["samples"].get<U>()+1;
            m["pool_B"]=pool;m["free_B"]=free;m["largest_B"]=largest;
            for(auto key:{"min_free_B","min_largest_B"}){
                U n=string(key)=="min_free_B"?free:largest;
                if(m[key].is_null() || m[key]>n)m[key]=n;
            }
        };
        add(memory6);
        if(id>=0 && active6.is_object() && active6["task"]==id)add(task_memory6);
    }
    // This challenge is independent of all mutation challenges. No raw
    // session id is a capability. Do not consume control nonces on GET.
    int snapshot6(const string& proof_read,const string& sid,J& result){
        Guard lock(mu);
        const auto t=now();
        if(proof_read.empty()){
            if(!fresh || !enabled)return 423;
            if(read_nonce6.empty() || t>=read_until6){
                read_nonce6=fresh();read_until6=end_at(t,nonce_life);
            }
            if(!hex(read_nonce6,32))return 503;
            result={{"schema","ps5lm-read-v1"},{"run",run},{"epoch",epoch},
                    {"read_nonce",read_nonce6},{"read_expires",std::to_string(read_until6)}};
            return 200;
        }
        if(!verify || !grammar(proof_read) || !verify(proof_read))return 403;
        auto f=fields(proof_read);
        if(f.size()!=8 || f[1]!="sd-read-v1" || f[2]!=run || f[3]!=epoch ||
           f[4]!=read_nonce6 || !hex(f[4],32) || f[5]!=std::to_string(read_until6) ||
           f[6]!=(sid.empty()?"-":sid) || now()>=read_until6)return 409;
        read_nonce6.clear();
        result=status();
        if(!kv.sid.empty() && kv.sid!=sid)result["kv"]=nullptr;
        const bool mounted=mounted6();
        const bool consistent=mounted && !pending6() && clean6 && !asleep && active6.is_null() &&
            !queued && !saving && !inflight;
        result["package_evidence"]=mounted?package6:J(nullptr);
        result["visit"]=returned6?J(visit6.visit):J(nullptr);
        if(returned6){
            result["source_run"]=visit6.source;
            result["sd_run"]=visit6.run;
        }
        result["retained_verified"]=retained6;
        if(retained6){
            result["retained_id"]=visit6.id;result["retained_sha"]=visit6.sha;
            result["retained_bytes"]=std::stoull(visit6.bytes);
        }
        result["admission"]={{"schema","ps5lm-admission-v1"},{"engine","lm"},{"run",run},
            {"package_hash",package},{"mount_current",mounted},{"pending_clear",clean6 && !pending6()},
            {"native_quiet",consistent},{"profile_writes_idle",clean6},{"settings_sha256",settings6.empty()?J(nullptr):J(settings6)},
            {"queued",queued},{"saving",saving},{"inflight",inflight},{"sleeping",asleep},
            {"active_task",active6},{"slot",slot6},{"transition",action},{"phase",phase}};
        auto& admission=result.at("admission");
        admission["kv_cross_boot"]=mounted && portable6();
        const auto observed=menu6::admission::inspect(admission,package6,hash);
        if(wire.empty() && (phase=="open" || phase=="kv_saved" || phase=="kv_released" || phase=="armed")){
            admission_nonce6.clear();
            if(consistent && !observed.empty() && live(now())){
                if(install_snapshot6.empty())install_snapshot6=observed;
                if(install_snapshot6==observed)admission_nonce6=nonce;
            }
            admission["entry_observed"]=!admission_nonce6.empty();
        }
        result["launch_receipt"]=launch6;
        if(launch6.is_object() && slot6.is_object())result["launch_receipt"]["projector_loaded"]=model6;
        result["profile_receipt"]=profile6;
        if(profile6.is_object()){
            auto& p=result["profile_receipt"];p["stats"]=memory6;p["tap_receipt"]=tap6;
            p["counts"]=slot6.is_object() && active6.is_null() && !queued && !pending6()?slot6["counts"]:J(nullptr);
            if(memory6.is_object() && memory6.contains("free_B") && memory6["valid"]==true && memory6["complete"]==true){
                p["stats"]["free_mib"]=memory6["free_B"].get<U>()>>20;
                p["stats"]["largest_mib"]=memory6["largest_B"].get<U>()>>20;
            }
        }
        result["task_receipt"]=!sid.empty() && sid==session6 && active6.is_null()?task6:J(nullptr);
        result["checkpoint_receipt"]=nullptr;result["verified_pairs"]=J::array();
        if(!sid.empty() && sid==kv.sid && kv.info.contains("pair_id") && hex(kv.save,64)){
            auto r=kv.info;
            r.update(J{{"schema","ps5lm-checkpoint-v1"},{"run",kv.run},{"guard",kv.guard},
                 {"sid_sha256",sid},{"profile_hash",kv.base},{"owner",kv.owner},{"slot",0},
                 {"state",kv.result},{"save_sha",kv.save},{"release_sha",kv.release},{"image_sha",kv.image}});
            result["checkpoint_receipt"]=r;
            if(kv.result=="restored" && kv.restored_run==run && phase=="open"){
                r.update(J{{"restored_run",run},{"restored_guard",kv.restored_guard}});
                r.update(kv.loaded);result["verified_pairs"].push_back(r);
            }
        }
        return 200;
    }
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
        purpose=phase=="kv_saved"?"kv-release":phase=="kv_released"?(kv.mode=="web"?"web":"preview"):
            phase=="ready_locked"?"confirm":phase=="confirmed"?"request":
            phase=="rollback_pending"?"restore":phase=="armed"?"klein":phase=="open"?(step=="0"?"preview":"arm"):"";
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
        if(phase=="kv_released"){
            kv_salt=value;
            value=hash("BK1|"+kv.release+"|"+kv_salt).substr(0,32);
        }
        nonce=value;stamp=issued;
    }
    J status(){
        Guard g(mu);
        if(ready && boot.empty() && storage){
            boot=storage();
            if(!hex(boot,64))ready=false;
        }
        challenge();
        return J{{"kv",kv.status(hash)},{"touched",touched},{"phase",phase},{"boot_hash",boot},{"observed_us",std::to_string(now())},{"epoch",epoch},{"run",run},{"source_run",source},
            {"owner",owner},{"step",step},{"ticket",ticket},{"binding",binding},
            {"base_hash",base},{"active_hash",active},{"package_hash",package},
            {"deadline_us",std::to_string(deadline)},{"proof",proof},{"ready",ready&&enabled},
            {"challenge",{{"nonce",nonce},{"kv_salt",phase=="kv_released"?kv_salt:""},{"purpose",purpose},{"stamp",std::to_string(stamp)},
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
    int submit(const string& op,const string& raw,const string& session={}){
        if(raw.size()>1531)return 413;
        if(raw.empty() || raw.back()!='\n')return 400;
        const auto packet=raw.substr(0,raw.size()-1);
        if(!grammar(packet))return 400;
        Guard g(mu);
        if(!enabled || !ready || asleep || !hex(boot,64))return 423;
        if(!verify(packet))return 403;
        if((op=="preview" || op=="arm" || op=="web" || op=="klein" ||
            op=="kv-save" || op=="kv-release") && !mounted6())return 423;
        const auto f=fields(packet);
        const size_t ix=op=="confirm"?9:(op=="arm" || op=="klein" || op=="web" || op.rfind("kv-",0)==0)?3:2;
        if(f.size()<=ix || !hex(f[ix],32))return 400;
        if(!wire.empty() || nonce.empty() || f[ix]!=nonce)return 409;
        const bool plain=phase=="open" && owner=="-" && step=="0" && !deadline &&
            active==base && ticket.empty() && binding.empty();
        const bool released=phase=="kv_released" && !kv.release.empty();
        const bool start=op=="kv-save" && plain && touched;
        const bool cancel=op=="kv-abort" && (released || phase=="kv_saved");
        const bool browser=op=="web" && ((plain && !touched) || (released && kv.mode=="web"));
        if((op!=purpose && !browser && !start && !cancel) || queued || saving || inflight)return 423;
        if(op=="kv-save"){
            if(!start || f.size()!=15 || !hex(session,64) || f[9]!=session ||
               f[4]!=std::to_string(stamp))return 409;
            BaseKV k;
            k.id=nonce;k.sid=session;k.owner=f[12];k.mode=f[13];k.guard=f[11];k.run=run;
            k.base=base;k.package=package;k.boot=boot;k.epoch=epoch;
            if(!k.valid() || !k.match_save(f))return 409;
        }else if(op=="kv-release" || op=="kv-abort"){
            if((!cancel && phase!="kv_saved") || session!=kv.sid || !kv.match_control(f,op) ||
               f[4]!=std::to_string(stamp))return 409;
        }else if(op=="confirm"){
            if(phase!="ready_locked" || !returned6 || !retained6 || f.size()!=18 || f[1]!="sd-back-v3" ||
               f[15]!=visit6.id || f[16]!=visit6.bytes || f[4]!=visit6.sha || f[2]!=ticket || f[3]!=binding ||
               !hex(f[4],64) || !hex(f[5],64) || f[6]!=owner || f[7]!=source || f[8]!=run ||
               f[10]!=std::to_string(stamp) || f[11]!=std::to_string(deadline) ||
               f[12]!=base || f[13]!=active || f[14]!=package)return 409;
        }else if(op=="web"){
            if(!browser || f.size()!=13 || f[1]!="sd-web-v1" || f[2]!=run ||
               f[4]!=std::to_string(stamp) || f[5]!=base || f[6]!=package || f[7]!=epoch ||
               !hex(f[8],32) || !hex(f[9],64) || !hex(f[10],64) || f[11]!=boot)return 409;
        }else if(op=="klein"){
            // Signed AFTER ARM and the last check of the saved conversation.
            // No path or process name ever comes from the caller.
            if(phase!="armed" || f.size()!=14 || f[1]!="sd-klein-v3" ||
               f[2]!=run || f[4]!=std::to_string(stamp) || !deadline ||
               f[5]!=std::to_string(deadline) || f[6]!=ticket || f[7]!=binding ||
               !hex(f[8],32) || !hex(f[9],64) || !hex(f[10],64) || !hex(f[11],64) ||
               !hex(f[12],64) || f[10]==f[12])return 409;
        }else if(op=="arm"){
            if(f.size()!=15 || f[11]!=boot || f[12]!=package || f[13]!=epoch || f[1]!="sd-arm-v2" || f[2]!=run || f[4]!=std::to_string(stamp) ||
               f[5]!=owner || f[6]!=step || f[7]!=std::to_string(deadline) ||
               f[8]!=base || f[9]!=active || !hex(f[10],64))return 409;
        }else if(op=="preview" && !(plain && !touched) &&
                 !(released && kv.mode=="k1" && f.size()==9 && f[5]==kv.owner))return 423;
        else if(f.size()!=9 || f[1]!=run || f[3]!=std::to_string(stamp) || f[4]!=base ||
                 (op=="restore" && (f[5]!=owner || f[7]!="restore=0.-")) ||
                 (op=="preview" && f[7].rfind("preview=",0)))return 409;
        if((op=="kv-save" || op=="kv-release") &&
           (admission_nonce6!=nonce || !same_install6() || !portable6()))return 423;
        if((op=="web" || op=="klein") &&
           (admission_nonce6!=nonce || !same_install6()))return 423;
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
        if(kv.result=="restored")kv.result="superseded";
        touched=true;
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
template<class Headers> string session_digest(const Headers& headers){
    if(!bus.hash)return {};
    string result;
    for(const auto& item:headers){
        string key=item.first;
        for(auto& c:key)if(c>='A' && c<='Z')c=char(c+32);
        if(key!="x-ps5lm-session")continue;
        if(!result.empty() || item.second.empty() || item.second.size()>128)return {};
        for(unsigned char c:item.second)if(c<33 || c>126 || c=='$' || c=='{' || c=='}')return {};
        result=bus.hash(item.second);
    }
    return result;
}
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
