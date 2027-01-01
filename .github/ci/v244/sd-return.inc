// SPDX-License-Identifier: GPL-3.0-or-later
// Included inside link_settings. One cold return to the *already active* vision
// trial. An intent is not a launch command. No client path, profile blob or
// previous preview can authorize the new process.
namespace sd1 {
using std::string;

inline U clock_us(){
    return U(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
}
inline bool absent(const string& path){
    return ::access(path.c_str(),F_OK)!=0 && errno==ENOENT;
}
inline bool signed_exact(const string& wire,const string& body,const uint8_t* key){
    if(body.size()>1400 || wire.size()!=body.size()+129 || wire.compare(0,body.size(),body) ||
       wire[body.size()]!='|' || !hex(wire.substr(body.size()+1),128))return false;
    auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    const auto sig=wire.data()+body.size()+1;
    uint8_t bytes[64];
    for(size_t n=0;n<64;++n)bytes[n]=uint8_t(16*digit(sig[2*n])+digit(sig[2*n+1]));
    return crypto_ed25519_check(bytes,key,reinterpret_cast<const uint8_t*>(body.data()),body.size())==0;
}
inline string fresh(){
    unsigned char bytes[16];
    const int fd=::open("/dev/urandom",O_RDONLY|O_NONBLOCK);
    if(fd<0)return {};
    const bool ok=::read(fd,bytes,sizeof bytes)==ssize_t(sizeof bytes);
    if(::close(fd)!=0 || !ok)return {};
    string v;
    for(auto b:bytes){
        constexpr char digits[]="0123456789abcdef";
        v+=digits[b>>4];v+=digits[b&15];
    }
    return v.find_first_not_of('0')==string::npos?string{}:v;
}
inline string intent_path(const string& root){
    return storage244::profiles(root)+"/sd1.intent";
}
// The title creates this file in its own non-writable-to-others cache
// hierarchy. It never uses the FTP inbox as authority for the old session.
inline bool private_parent(const string& root,struct stat& parent){
    struct stat cache{};
    using storage244::Kind;
    return storage244::probe(root+"/cache",&cache)==Kind::directory &&
        storage244::probe(storage244::profiles(root),&parent)==Kind::directory &&
        !(cache.st_mode&0022) && !(parent.st_mode&0022) && parent.st_uid==cache.st_uid;
}
inline bool reserve(const string& root,const string& body){
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    const auto path=intent_path(root);
    struct stat parent{},st{};
    if(!private_parent(root,parent)||body.empty()||body.size()>limit)return false;
    const int fd=::open(path.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    if(fd<0)return false;
    const bool ok=::fstat(fd,&st)==0 && st.st_uid==parent.st_uid && (st.st_mode&07777)==0600 &&
        storage244::single_file(path,st) && ::write(fd,body.data(),body.size())==ssize_t(body.size()) &&
        ::fsync(fd)==0;
    if(::close(fd)==0 && ok)return true;
    ::unlink(path.c_str());
#endif
    return false;
}
inline string claim(const string& root){
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    const auto path=intent_path(root);
    if(absent(path))return {};
    struct stat parent{},st{};
    if(!private_parent(root,parent))return {};
    const int fd=storage244::open_read(path);
    if(fd<0)return {};
    char buf[limit+1];
    bool ok=::fstat(fd,&st)==0 && st.st_uid==parent.st_uid && (st.st_mode&07777)==0600 &&
        storage244::single_file(path,st) && st.st_size>0 && st.st_size<=off_t(limit);
    // Only the winner of unlink can proceed. Burn before publishing a
    // challenge, even for an expired intent or an ordinary intervening boot.
    if(ok)ok=::unlink(path.c_str())==0 && ::read(fd,buf,sizeof buf)==st.st_size;
    if(::close(fd)==0 && ok)return string(buf,size_t(st.st_size));
#endif
    return {};
}
inline bool vision(const Profile& p,const Map& m){
    U ctx=0,moe=0;
    if(!profile11::valid_menu(m) || !ltrial::compatible(p.confirmed244,m) ||
       !number(m.at("-c"),ctx) || !ctx || !number(m.at("--moe-cache-mib"),moe) || !moe ||
       p.confirmed.at("PS5LM_HEADLESS")!="on" || p.confirmed.at("-np")!="1" ||
       p.confirmed.at("--mmproj")!="off" || m.at("--mmproj")!="on" ||
       m.at("--spec-type")!="draft-dflash2" || m.at("--moe-stream")!="on")return false;
    auto expected=p.confirmed;
    for(const char* k:{"-c","--moe-cache-mib","--mmproj"})expected.at(k)=m.at(k);
    return expected==m;
}
// Read-only: do not consume pending dashboard changes, even during the handshake.
inline bool saved(const Profile& p){
    Profile disk;
    disk.open(p.root,true);
    return disk.has_confirmed && !disk.recovered && !disk.trial &&
        disk.confirmed==p.confirmed && disk.selected==p.confirmed &&
        disk.confirmed244==p.confirmed244 && disk.selected244==p.confirmed244 &&
        disk.saved_ui24==p.saved_ui24 && absent(p.root+"/model.txt") && absent(p.root+"/text-only");
}
struct Return {
    string package,record,go,armed,ready_proof,target;
    bool challenged=false;
    bool direct()const{return !ready_proof.empty();}
    bool locked()const{return direct()||!armed.empty();}
    // Called at the title entry, before scan, menu handling or a possible
    // early return. A normal boot never waits for a new file.
    void collect(const string& root){
        record=claim(root);
        go=take(root+"/link-sd1.go");
        // A pre-positioned or late reply cannot confirm this process.
        if(!absent(root+"/link-sd1.confirm")){
            take(root+"/link-sd1.confirm");
            go.clear();
        }
    }
    bool arm(const Profile& p,const string& wire,const uint8_t* key,const string& run,
             const string& owner,const string& step,const string& nonce,U stamp,U now,U deadline){
        U origin=0;
        if(locked() || !hex(package,128) || !p.temporary15 || !hex(owner,32) || step!="1" ||
           !number(run,origin) || !origin || !hex(nonce,32) || stamp<origin || now<stamp ||
           now-stamp>challenge || now>=deadline || p.live_ui24!=p.saved_ui24 ||
           p.active244!=p.confirmed244 || !vision(p,p.active) ||
           !absent(p.root+"/link-sd1.go") || !absent(p.root+"/link-sd1.confirm"))return false;
        const auto base=full24(p.confirmed,p.saved_ui24,p.confirmed244);
        const auto active=full24(p.active,p.live_ui24,p.active244);
        const auto prefix="L01|sd-arm-v1|"+run+"|"+nonce+"|"+std::to_string(stamp)+"|"+owner+"|"+
            step+"|"+std::to_string(deadline)+"|"+base+"|"+active+"|";
        if(wire.size()!=prefix.size()+64+129)return false;
        const auto session=wire.substr(prefix.size(),64);
        if(!hex(session,64)||!signed_exact(wire,prefix+session,key))return false;
        const auto salt=fresh();
        if(salt.empty() || !saved(p))return false;
        const auto signed_at=clock_us();
        if(signed_at<now || signed_at-stamp>challenge || signed_at>=deadline)return false;
        // Only a fixed-schema snapshot, never an old signed command.
        const auto data="SD1|"+salt+"|"+run+"|"+std::to_string(stamp)+"|"+std::to_string(deadline)+
            "|"+owner+"|"+step+"|"+session+"|"+base+"|"+active+"|"+p.active.at("-c")+"|"+
            p.active.at("--moe-cache-mib")+"|"+package;
        if(!reserve(p.root,data))return false;
        const auto committed=clock_us();
        if(committed<signed_at || committed-stamp>challenge || committed>=deadline){
            ::unlink(intent_path(p.root).c_str());return false;
        }
        armed=digest({{"#sd-intent-v1",data}});
        return true;
    }
    bool resume(Profile& p,U run,const uint8_t* key,string& owner,string& step,U& deadline){
        if(record.empty() || go.empty() || !hex(package,128) || p.temporary15 ||
           p.live_ui24!=p.saved_ui24 || !absent(p.root+"/link-sd1.confirm"))return false;
        auto data=std::move(record);
        record.clear();
        if(data.find_first_not_of("0123456789abcdefSD|")!=string::npos)return false;
        std::array<string,13> v;
        size_t pos=0;
        for(auto& f:v){
            const auto bar=data.find('|',pos);
            if((bar==string::npos)!=(&f==&v.back()) || bar==pos)return false;
            f=data.substr(pos,bar-pos);
            pos=bar+1;
        }
        U source=0,issued=0,end=0,ctx=0,moe=0;
        const auto now=clock_us();
        if(v[0]!="SD1" || !hex(v[1],32) || !number(v[2],source) || !source ||
           !number(v[3],issued) || issued<source || run<=issued || now<run ||
           !number(v[4],end) || now>=end || !hex(v[5],32) || v[6]!="1" ||
           !hex(v[7],64) || v[8]!=full24(p.confirmed,p.saved_ui24,p.confirmed244) ||
           !number(v[10],ctx) || !number(v[11],moe) || v[12]!=package)return false;
        auto m=p.confirmed;
        m.at("-c")=v[10];m.at("--moe-cache-mib")=v[11];m.at("--mmproj")="on";
        if(!vision(p,m) || v[9]!=full24(m,p.saved_ui24,p.confirmed244))return false;
        const auto ticket=digest({{"#sd-intent-v1",data}});
        const auto prefix="L01|sd-go-v1|"+ticket+"|"+v[7]+"|";
        if(go.size()!=prefix.size()+64+129)return false;
        const auto result=go.substr(prefix.size(),64);
        if(!hex(result,64) || !signed_exact(go,prefix+result,key))return false;
        const auto nonce=fresh();
        const auto stamp=clock_us();
        if(nonce.empty() || stamp<now || stamp>=end || !saved(p))return false;
        // A newly signed challenge binds this title process and the exact SD
        // result to the original owner, source run, lease and both profiles.
        const auto body="L01|sd-back-v1|"+ticket+"|"+v[7]+"|"+result+"|"+v[5]+"|"+v[2]+"|"+
            std::to_string(run)+"|"+nonce+"|"+std::to_string(stamp)+"|"+v[4]+"|"+v[8]+"|"+v[9];
        const auto inbox=p.root+"/link-sd1.confirm";
        if(body.size()>1400 || !reply(p.root+"/link-sd1.challenge",body+"\n"))return false;
        challenged=true;
        auto valid=[&]{const auto t=clock_us();return t>=stamp && t-stamp<=challenge && t<end;};
        while(valid()){
            if(!absent(inbox)){
                const auto proof=take(inbox);
                if(!signed_exact(proof,body,key) || !valid() || !saved(p) || !valid())return false;
                ready_proof=digest({{"#sd-ready-v1",body}});
                target=v[9];owner=v[5];step=v[6];deadline=end;
                p.active=p.selected=m;p.temporary15=true;
                return true;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(25));
        }
        return false;
    }
    bool matches(const Profile& p)const{
        return direct() && p.temporary15 && p.live_ui24==p.saved_ui24 &&
            p.active244==p.confirmed244 && p.active==p.selected && p.active244==p.selected244 &&
            target==full24(p.active,p.live_ui24,p.active244);
    }
};
} // namespace sd1
