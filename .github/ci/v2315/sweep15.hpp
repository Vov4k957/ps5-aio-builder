// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "profile11.hpp"
#include "monocypher-ed25519.h"
#include "sweep15-key.hpp"
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <array>
#include <string>
#include <vector>

// No user-supplied paths. No FTP input is ever parsed by the settings reader.
// Only an authorized, in-memory trial can cross LoadExec. A normal start,
// crash recovery or a controller restart always sees the unchanged profile.
namespace sweep15 {
using U = unsigned long long;
using Map = profile11::Map;
using Profile = profile11::Profile;
constexpr U second=1000000, lease=120*second, challenge=20*second;
constexpr size_t limit=1530;
inline bool hex(const std::string& s,size_t n) {
    return s.size()==n && s.find_first_not_of("0123456789abcdef")==std::string::npos;
}
inline std::string digest(const Map& m) {
    std::string canon, result;
    for(const auto &[key,value]:m)canon+=key+"="+value+"\n";
    uint8_t bytes[64];
    crypto_sha512(bytes,reinterpret_cast<const uint8_t*>(canon.data()),canon.size());
    const char symbols[]="0123456789abcdef";
    for(auto byte:bytes){ result+=symbols[byte>>4]; result+=symbols[byte&15]; }
    return result;
}
inline bool number(const std::string& s,U& v) {
    v=0;
    if(s.empty() || s.size()>18 || (s.size()>1 && s.front()=='0'))return false;
    for(char c:s){
        if(c<'0' || c>'9')return false;
        v=v*10+unsigned(c-'0');
    }
    return true;
}
inline bool permit(const std::string& k) {
    static const char *const keys[]={
        "-c","-ctk","-ctv","-fa","-b","-ub","--moe-cache-mib",
        "--ctx-checkpoints","--checkpoint-min-step","--spec-type","--spec-draft-n-max",
        "PS5LM_MINP","PS5LM_SEED","PS5LM_BUDGET","PS5LM_KPOOL","PS5LM_HINTS",
        "PS5LM_APR236","PS5LM_COPY236","PS5LM_ROWS236","LLAMA_GATE_INP_QUANT",
        "GGML_VK_PRERECORD","PS5LM_LOAD_BUFFERS","LLAMA_REPLY_AS_GENERATED",
        "PS5LM_FFN236","PS5LM_IQ236","PS5LM_CACHE236","PS5LM_PREFETCH_FINAL",
        "PS5LM_PAIR_FINAL","PS5LM_QSA2","PS5LM_RECORD2","PS5LM_PREFILL2",
        "PS5LM_INDEX2","PS5LM_PACK2","PS5LM_HEAD2","PS5LM_STATE2","PS5LM_ROUTER2",
        "PS5LM_SAMPLE2","PS5LM_WINDOW236"
    };
    for(auto name:keys)if(k==name)return true;
    return false;
}
inline bool allowed(const Map &base,const Map &m) {
    if(!profile11::valid_menu(m) || !profile11::valid_menu(base))return false;
    const auto n=[&](const char*k){return std::atoi(m.at(k).c_str());};
    if(m.at("-np")!="1" || m.at("PS5LM_HEADLESS")!="on" ||
       m.at("--moe-stream")!="on" || m.at("-fit")!="off" ||
       n("-c")>std::atoi(base.at("-c").c_str()) ||
       (m.at("-b")!="auto" && n("-b")<n("-ub")))return false;
    // Do not turn a short trial into an unbounded allocation on a full context.
    if(n("-c")>32768 && (n("--moe-cache-mib")>7680 || n("-ub")>256 ||
        m.at("-ctk")=="f16" || m.at("-ctv")=="f16"))return false;
    return true;
}
struct Packet {
    std::string run,nonce,owner,step;
    U stamp=0,index=0;
    Map values;
};
inline bool parse(const std::string &wire,const Map &base,U now,Packet &out,
                  const uint8_t *key=public_key15) {
    // S15|run|challenge|stamp|base digest|session|step|changes|signature
    if(wire.size()>limit || wire.size()<220 ||
       wire.find_first_not_of("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_.,|=-")!=std::string::npos)return false;
    std::array<std::string,9> f;
    size_t i=0;
    for(size_t j=0;j<8;++j){
        auto at=wire.find('|',i);
        if(at==std::string::npos || at==i)return false;
        f[j]=wire.substr(i,at-i);i=at+1;
    }
    f[8]=wire.substr(i);
    U run=0,stamp=0,index=0;
    if(f[0]!="S15" || !number(f[1],run) || !run || !hex(f[2],32) ||
       !number(f[3],stamp) || stamp<run || now<stamp || now-stamp>challenge ||
       !hex(f[4],128) || !hex(f[5],32) || !number(f[6],index) || index>256 ||
       !hex(f[8],128) || (index==0 && f[7]!="-"))return false;
    const auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    uint8_t signature[64];
    for(size_t j=0;j<64;j++)signature[j]=uint8_t(digit(f[8][2*j])*16+digit(f[8][2*j+1]));
    if(crypto_ed25519_check(signature,key,reinterpret_cast<const uint8_t*>(wire.data()),i-1)!=0 ||
       f[4]!=digest(base))return false;
    Map m=base;
    if(f[7]!="-"){
        std::string prior;
        for(size_t p=0;;){
            size_t q=f[7].find(',',p);
            auto kv=f[7].substr(p,q-p);
            size_t eq=kv.find('=');
            if(eq==std::string::npos || eq==0 || eq==kv.size()-1)return false;
            auto k=kv.substr(0,eq);
            if(k<=prior || !permit(k) || !m.count(k))return false;
            prior=k;m.at(k)=kv.substr(eq+1);
            if(q==std::string::npos)break;
            p=q+1;
        }
    }
    if(index && !allowed(base,m))return false;
    out={f[1],f[2],f[5],f[6],stamp,index,std::move(m)};
    return true;
}
// Do not block on special files. Require complete, bounded uploads, then
// unlink the fixed inbox before considering any side effects.
inline std::string take(const std::string& path) {
    if(::access(path.c_str(),F_OK)!=0)return {};
    int flags=O_RDONLY|O_NONBLOCK;
#ifdef O_NOFOLLOW
    flags|=O_NOFOLLOW;
#endif
    const int fd=::open(path.c_str(),flags);
    if(fd<0)return {};
    char buf[limit+2];
    struct stat s{};
    const auto n=(!::fstat(fd,&s) && S_ISREG(s.st_mode) && s.st_size>0 &&
                  s.st_size<=static_cast<off_t>(limit+1))?::read(fd,buf,sizeof(buf)):-1;
    ::close(fd);
    if(::unlink(path.c_str()) || n<2 || n!=s.st_size || buf[n-1]!='\n')return {};
    return std::string(buf,size_t(n-1));
}
inline bool reply(const std::string &path,const std::string& data) {
    const auto tmp=path+".new";
    ::unlink(tmp.c_str());
    const int fd=::open(tmp.c_str(),O_WRONLY|O_CREAT|O_EXCL,0644);
    if(fd<0)return false;
    const bool ok=::write(fd,data.data(),data.size())==ssize_t(data.size()) && ::fchmod(fd,0644)==0;
    const int rc=::close(fd);
    if(ok && !rc && !std::rename(tmp.c_str(),path.c_str()))return true;
    ::unlink(tmp.c_str());return false;
}
struct Control {
    std::string run,owner="-",step="0",nonce,next;
    U stamp=0,deadline=0;
    bool eligible_boot=false,enabled=false,ready=false;
    const uint8_t *key=public_key15;
    bool active()const{return step!="0";}
    static bool clean(const Profile&p){
        return p.has_confirmed && !p.trial && !p.recovered && p.active==p.selected
            && profile11::valid_menu(p.confirmed) && p.confirmed.at("PS5LM_HEADLESS")=="on";
    }
    void boot(Profile&p,U start,U now,bool local,bool package,int argc,char **argv){
        run=std::to_string(start);
        eligible_boot=local;
        enabled=local && clean(p) && p.active==p.confirmed;
        if(!enabled || !package || argc<=0 || !argv)return;
        // The title CRT forwards LoadExec arguments. A dropped or truncated
        // argument fails closed, with no pending trial file to replay.
        for(int i=0;i<argc && i<4;i++){
            if(!argv[i] || std::strncmp(argv[i],"S15|",4))continue;
            Packet trial;
            if(parse(argv[i],p.confirmed,now,trial,key) && trial.index && trial.run!=run){
                owner=trial.owner;step=trial.step;
                p.active=p.selected=trial.values;
                p.temporary15=true;
                deadline=now+lease;
            }
            return;
        }
    }
    void confirmed(const Profile &p,U now){
        enabled=eligible_boot && clean(p);
        ready=enabled;
        if(active())deadline=now+lease;
    }
    bool accept(const std::string& wire,const Profile &p,U now,bool idle) {
        Packet q;
        if(!enabled || !idle || !ready || !clean(p) || nonce.empty() ||
           !parse(wire,p.confirmed,now,q,key) || q.nonce!=nonce ||
           q.stamp!=stamp || q.run!=run || (active() && q.owner!=owner))return false;
        if(q.index==0 ? !active() : q.index!=U(std::atoi(step.c_str()))+1)return false;
        nonce.clear();
        next=q.index?wire:std::string{};
        return true;
    }
    // Called on the title thread, never the HTTP thread. All restarts still
    // use restart2313::reserve and the existing final in-flight check.
    bool poll(const Profile &p,U now,bool idle,bool failed,bool freeToRestart){
        next.clear();
        if(!enabled)return false;
        if(active() && (now>=deadline || failed)){
            nonce.clear();
            return freeToRestart;
        }
        if(!idle){nonce.clear();return false;}
        const auto root=p.root+"/sweep15.";
        const auto wire=take(root+"cmd");
        if(!wire.empty()){
            const bool ok=accept(wire,p,now,idle && freeToRestart);
            nonce.clear();
            if(ok)return true;
        }
        const auto ask=take(root+"ask");
        if(hex(ask,32)){
            nonce.clear();
            const bool eligible=idle && ready && clean(p) && freeToRestart;
            const auto body="R15|"+ask+"|"+std::to_string(now)+"|"+run+"|"+
                digest(p.confirmed)+"|"+digest(p.active)+"|"+owner+"|"+step+"|"+
                (eligible?"ready":"busy")+"\n";
            if(reply(root+"status",body) && eligible){nonce=ask;stamp=now;}
        }
        return false;
    }
    void cancel(){next.clear();nonce.clear();}
};
} // namespace sweep15
