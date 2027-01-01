// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "ps5lm-lora1.hpp"
#include "auto24.hpp"
#include <algorithm>
#include <chrono>
#include <thread>
#include "storage244.hpp"
#include "monocypher-ed25519.h"
#include "link-owner.hpp"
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
// crash recovery or a Link restart always sees the unchanged profile.
namespace link_settings {
using U = unsigned long long;
using Map = profile11::Map;
using Profile = profile11::Profile;
constexpr U second=1000000, challenge=20*second;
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
// The direct Link interface carries one index per menu/UI entry. Use the same ordered table at both ends.
// Bind schema, UI, original snapshot and current state to the signed challenge.
inline std::string full24(Map m,const Map &ui,const std::string &weights){
    m.emplace("#link","L01");
    m.emplace("#catalog",ltrial::catalog);
    m.emplace("#weights",weights);
    m.insert(ui.begin(),ui.end());
    m.emplace("#schema",digest(profile11::choices24()));
    return digest(m);
}
struct Packet {
    std::string run,nonce,owner,step;
    U stamp=0,index=0,seconds=0;
    Map values,ui;
    char op=0; std::string weights;
};
inline bool parse(const std::string &wire,const Map &base,const Map &ui,const std::string &original,U now,Packet &out,
                  const uint8_t *key=link_owner_key){
    if(wire.size()>limit || wire.size()<220 ||
       wire.find_first_not_of("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_.,|=-")!=std::string::npos)return false;
    std::array<std::string,9> f;
    size_t i=0;
    for(size_t j=0;j<8;++j){
        auto at=wire.find('|',i);
        if(at==std::string::npos||at==i)return false;
        f[j]=wire.substr(i,at-i);i=at+1;
    }
    f[8]=wire.substr(i);
    U run=0,stamp=0,index=0,sec=0;
    if(f[0]!="L01"||!number(f[1],run)||!run||!hex(f[2],32)||!number(f[3],stamp)||
       stamp<run||now<stamp||now-stamp>challenge||!hex(f[4],128)||!hex(f[5],32)||
       !number(f[6],index)||!hex(f[8],128)||!profile11::valid_ui24(ui))return false;
    const auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    uint8_t signature[64];
    for(size_t j=0;j<64;j++)signature[j]=uint8_t(digit(f[8][2*j])*16+digit(f[8][2*j+1]));
    if(crypto_ed25519_check(signature,key,reinterpret_cast<const uint8_t*>(wire.data()),i-1)!=0||
       f[4]!=full24(base,ui,original))return false;
    // The command vocabulary belongs to the signed Link request. Reject
    // every other operation including legacy profile packets.
    const auto sep=f[7].find('=');
    if(sep==std::string::npos)return false;
    const auto verb=f[7].substr(0,sep);
    const char op=verb=="preview"?'t':verb=="restore"?'b':verb=="renew"?'r':verb=="warm"?'w':verb=="commit"?'c':0;
    const auto at=f[7].find('.',sep+1);
    if(!op||at==std::string::npos||!number(f[7].substr(sep+1,at-sep-1),sec)||
       sec>(~U(0)-now)/second|| (op!='t'&&op!='c'&&op!='r'&&op!='b'&&op!='w')||
       (op=='b'||op=='w')!=(index==0)||(op=='t'||op=='r')!=(sec!=0))return false;
    auto slots=f[7].substr(at+1);
    // W carries a split flag and one byte per content ID in catalog order.
    // The signed base includes the catalog digest, not a filesystem path.
    std::string weights=original;
    if(op!='b'){
        const size_t at=profile11::choices24().size()*2;
        if(slots.size()<at+3||slots.compare(at,2,".W")!=0)return false;
        weights=slots.substr(at+2);
        if(!ltrial::valid(weights)||(op=='c'&&weights[0]>='2'))return false;
        slots.resize(at);
    }
    Map m,u;
    if(op=='b'){
        if(slots!="-")return false;
        m=base;u=ui;
    }else{
        const auto &list=profile11::choices24();
        if(!hex(slots,list.size()*2))return false;
        size_t pos=0;
        for(const auto &[k,v]:list){
            const unsigned id=digit(slots[pos])*16+digit(slots[pos+1]);pos+=2;
            std::istringstream input(v);std::string value;
            for(unsigned n=0;n<=id;++n)if(!(input>>value))return false;
            (k.front()=='@'?u:m).emplace(k,value);
        }
        if(!profile11::valid_menu(m)||!ltrial::compatible(weights,m)||!profile11::valid_ui24(u))return false;
    }
    out={f[1],f[2],f[5],f[6],stamp,index,sec,std::move(m),std::move(u),op,weights};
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
#include "sd-return.inc"
// A signed, optional read-ahead. Never put synthetic tokens in the slot.
// The main loop advances at most one block while idle and abandons the
// remaining reads as soon as work arrives. No worker survives a reload.
struct PrefixReader244 {
    ltrial::PrefixFiles244 files;
    const char *result="idle";
    int fd=-1;
    size_t part=0;
    uint64_t offset=0,bytes=0;
    bool running=false,used=false;
    void close_part(){
        if(fd>=0){::close(fd);fd=-1;}
    }
    void end(const char *why){
        close_part();
        running=false;
        result=why;
        ltrial::prefix_hint.warm_status.store(why);
    }
    const char *start(){
        if(used)return "warm_already";
        files=ltrial::prefix_hint.snapshot();
        used=true;
        const bool found=files.valid(ltrial::trial.root);
        ltrial::prefix_hint.warm_tokens.store(found ? files.tokens : 0);
        ltrial::prefix_hint.warm_status.store(found ? "reading" : "learn");
        ltrial::prefix_hint.armed.store(true);
        if(!found)return "warm_learn";
        running=true;
        return "warm_read";
    }
    void tick(bool idle){
        if(!running)return;
        if(!idle){end("yield");return;}
#if defined(O_NOFOLLOW)
        const auto &p=files.parts[part];
        if(fd<0){
            fd=::open(p.path.c_str(),O_RDONLY|O_NONBLOCK|O_NOFOLLOW);
            struct stat st{};
            if(fd<0 || ::fstat(fd,&st) || !S_ISREG(st.st_mode) ||
               st.st_size<=0 || uint64_t(st.st_size)!=p.bytes){end("stale");return;}
        }
        static unsigned char block[256*1024];
        const auto count=std::min<uint64_t>(sizeof(block),p.bytes-offset);
        const auto got=::read(fd,block,size_t(count));
        if(got<=0){end("short");return;}
        bytes+=uint64_t(got);
        offset+=uint64_t(got);
        if(offset==p.bytes){
            close_part();
            offset=0;
            ++part;
            if(part==files.parts.size() || !files.parts[part].bytes)end("read");
        }
#else
        end("unsupported");
#endif
    }
};
struct Interface {
    PrefixReader244 prefix;
    sd1::Return sd;
    std::string run,owner="-",step="0",nonce,next,reason="ok";
    U stamp=0,deadline=0,duration=0;
    bool eligible_boot=false,enabled=false,ready=false;
    const uint8_t *key=link_owner_key;
    bool active()const{return step!="0";}
    static bool clean(const Profile&p){
        return p.has_confirmed&&!p.trial&&!p.recovered&&p.active==p.selected&&p.active244==p.selected244&&
          profile11::valid_menu(p.confirmed)&&profile11::valid_ui24(p.saved_ui24)&&
          profile11::valid_ui24(p.live_ui24);
    }
    void boot(Profile&p,U start,U now,bool local,bool package,int argc,char **argv,bool cold=false){
        run=std::to_string(start);
        eligible_boot=local;
        enabled=local&&clean(p)&&p.active==p.confirmed&&p.active244==p.confirmed244;
        if(enabled && cold && !package){
            // titleId-only launch. An argument for LoadExec is never a cold return.
            if(argc<0 || argc>4 || (argc && !argv))return;
            for(int i=0;i<argc;++i)if(argv[i] && !std::strncmp(argv[i],"L01|",4))return;
            sd.resume(p,start,key,owner,step,deadline);
            return;
        }
        if(!enabled||!package||argc<=0||!argv)return;
        for(int i=0;i<argc&&i<4;i++){
            if(!argv[i]||std::strncmp(argv[i],"L01|",4))continue;
            Packet q;
            if(parse(argv[i],p.confirmed,p.saved_ui24,p.confirmed244,now,q,key)&&q.op=='t'&&q.run!=run){
                owner=q.owner;step=q.step;
                p.active244=p.selected244=q.weights;p.active=p.selected=q.values;p.live_ui24=q.ui;p.temporary15=true;
                duration=q.seconds*second;deadline=now+duration;
            }
            return;
        }
    }
    void confirmed(const Profile &p,U now){
        enabled=eligible_boot&&clean(p);
        ready=enabled;
        if(sd.direct()){
            ready=enabled && sd.matches(p) && now<deadline;
            if(!ready)deadline=0;
        }else if(active())deadline=now+std::min(duration,~U(0)-now);
    }
    void cancel(){next.clear();nonce.clear();}
    bool reject(const char *why){reason=why;return false;}
    void clear_trial(){owner="-";step="0";deadline=duration=0;}
    bool accept(const std::string&wire,Profile &p,U now,bool idle){
        Packet q;
        if(!enabled||!idle||!ready||!clean(p)||nonce.empty())return reject("busy");
        if(wire.rfind("L01|sd-arm-v1|",0)==0){
            const auto one=nonce;nonce.clear();
            if(!sd.arm(p,wire,key,run,owner,step,one,stamp,now,deadline))return reject("sd1_denied");
            reason="ok";return false; // no restart on arming
        }
        if(!parse(wire,p.confirmed,p.saved_ui24,p.confirmed244,now,q,key))return reject("invalid_or_expired");
        if(q.nonce!=nonce||q.stamp!=stamp||q.run!=run)return reject("stale");
        if(active()&&q.owner!=owner)return reject("owner");
        nonce.clear();reason="ok";
        if(sd.locked() && q.op!='b')return reject("sd1_restore_only");
        if(q.op=='w'){
            if(active()||p.temporary15||p.active!=p.confirmed||p.active244!=p.confirmed244||
               q.values!=p.active||q.ui!=p.live_ui24||q.weights!=p.active244||
               !ltrial::trial.warm_prefix)return reject("warm_profile");
            reason=std::string(ltrial::prefix_hint.started.load()?"warm_busy":prefix.start())+"_"+q.owner;
            return false;
        }
        if(q.op=='b'){
            if(!active())return reject("no_trial");
            next.clear();return true;
        }
        if(q.op=='t'){
            U n=0;
            if(!number(step,n)||q.index!=n+1)return reject("step");
            next=wire;return true;
        }
        if(!active()||!p.temporary15||step!=q.step||q.values!=p.active||q.ui!=p.live_ui24||q.weights!=p.active244)
            return reject("profile");
        if(q.op=='r'){duration=q.seconds*second;deadline=now+duration;return false;}
        // Promotion is a separate signed command after observing this exact Ready.
        // No process restart and no unsigned pending state.
        if(p.live_ui24!=q.ui || !p.promote24())return reject("save");
        clear_trial();return false;
    }
    bool poll(Profile &p,U now,bool idle,bool failed,bool freeToRestart){
        next.clear();
        // If an earlier load fails or the PC vanishes, only an idle
        // scheduler may roll the process back to its confirmed settings.
        if(active()&&(now>=deadline||failed)){
            nonce.clear();return freeToRestart;
        }
        if(!enabled||!idle||!freeToRestart){nonce.clear();return false;}
        const auto root=p.root+"/link-settings.";
        const auto wire=take(root+"cmd");
        if(!wire.empty()){
            const bool reload=accept(wire,p,now,idle&&freeToRestart);
            nonce.clear();
            if(reload)return true;
        }
        const auto ask=take(root+"ask");
        if(hex(ask,32)){
            nonce.clear();
            const bool eligible=idle&&ready&&clean(p)&&freeToRestart;
            const auto detail=reason!="ok"?reason:sd.direct()?"sd1_ready_"+sd.ready_proof:
                !sd.armed.empty()?"sd1_armed_"+sd.armed:reason;
            const auto body="R01|"+ask+"|"+std::to_string(now)+"|"+run+"|"+
                full24(p.confirmed,p.saved_ui24,p.confirmed244)+"|"+full24(p.active,p.live_ui24,p.active244)+"|"+owner+"|"+step+"|"+
                (eligible?"ready":"busy")+"|"+detail+"|"+std::to_string(deadline)+"\n";
            if(reply(root+"status",body)&&eligible){nonce=ask;stamp=now;reason="ok";}
        }
        return false;
    }
};
}
