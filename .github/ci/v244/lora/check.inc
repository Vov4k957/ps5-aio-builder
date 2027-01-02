// SPDX-License-Identifier: GPL-3.0-or-later
#include "ps5lm-lora1.hpp"
#include "storage244.hpp"
#include "gguf.h"
#include <memory>
#include <chrono>
#include <cstring>
#include <cerrno>
#include <fstream>
#include <fcntl.h>
#include <unistd.h>
#include "../../third_party/llama.cpp/vendor/hash/sha256/sha256.h"
namespace startup244 {
    void update(sha256_t *,const unsigned char *,size_t);
    const char *backend();
}
namespace ltrial {
using Scan68=identity232::Capture68<disk_fast_hasher>;
#include "weights.inc"
inline std::string finish(sha256_t &h){
    unsigned char out[32];sha256_final(&h,out);
    std::string result;
    for(auto c:out){result+=hex[c>>4];result+=hex[c&15];}
    return result;
}
inline std::string hash(const std::string &value){
    sha256_t h;sha256_init(&h);
    sha256_update(&h,reinterpret_cast<const unsigned char*>(value.data()),value.size());
    return finish(h);
}
struct Inventory {
    std::string seal;
    bool full_scan=false;
    unsigned long long scan_bytes=0, read_us=0, hash_us=0;
    unsigned reused=0, hashed=0;
    static unsigned long long now_us(){
        using namespace std::chrono;
        return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
    }
    // A read-only packing declaration, never a verification receipt. Ordinary
    // startup has no dependency on /data indices, even after a failed Full.
    std::map<std::string,std::string> declared;
    std::string main_sample;
    void begin(const std::string &dir){
        const auto package=dir.substr(0,dir.find_last_of('/'));
        seal=identity232::marker(package);
        identity232::Launch68<disk_fast_hasher>::reset(package,seal);
        if(seal.empty())return;
        const auto path=package+"/ps5lm-modules.v1";
        struct stat st{};
        if(::stat(path.c_str(),&st)){
            if(errno!=ENOENT)failed=true;
            return;
        }
        constexpr size_t row=130;
        if(!S_ISREG(st.st_mode)||st.st_size<33||uint64_t(st.st_size)>33+row*max_modules||
           (st.st_size-33)%row){failed=true;return;}
        std::ifstream in(path,std::ios::binary);
        std::string key,value;
        if(!std::getline(in,key)||key!=seal){failed=true;return;}
        std::set<std::string> ids;
        for(size_t i=0;i<(uint64_t(st.st_size)-33)/row;++i){
            if(!std::getline(in,key)||!std::getline(in,value)||in.eof()||
               key.size()!=64||key.find_first_not_of(hex)!=std::string::npos||
               value.size()!=64||value.find_first_not_of(hex)!=std::string::npos||
               !declared.emplace(key,value).second||!ids.insert(value).second){
                failed=true;return;
            }
        }
        if(in.peek()!=EOF||in.bad())failed=true;
    }
    uint64_t main_bytes=0,ple_bytes=0;
    bool failed=false;
    std::string fingerprint(const std::string &path,const struct stat &st,unsigned role,bool full,
                            std::string *sample=nullptr){
        std::unique_ptr<std::FILE,decltype(&std::fclose)> f(std::fopen(path.c_str(),"rb"),std::fclose);
        if(!f)return {};
        // Same bounded sample for every valid module on every boot.
        std::string samples;
        const size_t n=std::min<uint64_t>(65536,st.st_size);
        samples.resize(n*2);
        if(std::fread(samples.data(),1,n,f.get())!=n||std::fseek(f.get(),-long(n),SEEK_END)||
           std::fread(samples.data()+n,1,n,f.get())!=n||std::fseek(f.get(),0,SEEK_SET))return {};
        std::string sampled244;
        if(!weights244::pages(path,uint64_t(st.st_size),sampled244))return {};
        samples.append(sampled244);
        const auto key=hash("module-sample-v1:"+std::to_string(st.st_size)+":"+hash(samples));
        if(sample)*sample=key;
        if(!full)return key;
        Scan68 disk;
        if(role&&!disk.begin(f.get(),path,role,st.st_size,sampled244))return {};
        sha256_t h;sha256_init(&h);
        std::vector<unsigned char> block(1<<20);
        uint64_t left=st.st_size;
        while(left){
            const size_t want=std::min<uint64_t>(left,block.size());
            const auto start=now_us();
            if(std::fread(block.data(),1,want,f.get())!=want)return {};
            const auto loaded=now_us();
            startup244::update(&h,block.data(),want);
            if(role)disk.add(block.data(),want);
            hash_us+=now_us()-loaded;
            read_us+=loaded-start;
            scan_bytes+=want;
            left-=want;
        }
        if(std::fgetc(f.get())!=EOF||std::ferror(f.get())||
           (role&&!disk.finish(f.get()))||std::fclose(f.release()))return {};
        ++hashed;
        return finish(h);
    }
    void add(const std::string &path,const ps5lm::ModelInfo &info,bool draft){
        struct stat st{};
        if(::stat(path.c_str(),&st)||!S_ISREG(st.st_mode)||st.st_size<24)return;
        Module m;
        m.path=path;m.bytes=st.st_size;m.draft=draft;
        m.sample=fingerprint(path,st,draft?3:0,false);
        if(m.sample.empty()){failed=true;return;}
        const auto it=declared.find(m.sample);
        m.pack_id=it!=declared.end();
        // Unknown modules get a distinct ID, never a synthetic digest pin.
        m.id=m.pack_id?it->second:hash("module-id-v1:"+m.sample+":"+hash(path.substr(path.find_last_of('/')+1)));
        // Do not collapse two files on a matching sample.
        for(const auto &other:modules)if(other.id==m.id){failed=true;return;}
        if(modules.size()>=max_modules){overflow=true;return;}
        std::unique_ptr<gguf_context,decltype(&gguf_free)> header(
            gguf_init_from_file(path.c_str(),{true,nullptr}),gguf_free);
        auto *g=header.get();
        auto str=[&](const char *key)->std::string{
            const auto k=g?gguf_find_key(g,key):-1;
            if(k<0||gguf_get_kv_type(g,k)!=GGUF_TYPE_STRING)return {};
            return gguf_get_val_str(g,k);
        };
        m.label=str("general.name");
        if(m.label.empty()||m.label.size()>160)m.label=path.substr(path.find_last_of('/')+1);
        for(auto &c:m.label)if(static_cast<unsigned char>(c)<32)c=' ';
        identify(m);
        if(!g||info.pkg_index||info.pkg_count>1)m.reason="GGUF";
        else if(draft&&info.arch=="dspine2"){
            m.spine=true;
            m.label="Tencent b8 Q8_0";
            m.tap="clsm";m.origin="gguf";m.causal="true";
            if(str("general.architecture")!="dspine2"||str("dspine2.layout")!="ps5lm-dspine2-v1"||
               str("dspine2.source_sha256")!="4ff56fbd6f3076f0ba9ff1545118d53203c0a74bd312d20f7cb6a0aa4e1abe9c"||
               info.n_layer!=5||info.n_embd!=2048||gguf_get_n_tensors(g)!=244||
               m.bytes!=662293536||!m.pack_id||m.id!="d7f67b592062cc00a8c719f8c5874698687c652ccf0bbc426c92f80147de9862")
                m.reason="неподдерживаемая ревизия DSpine2";
        }else if(draft){
            if(!info.ok||info.n_layer!=5||info.n_embd!=2048||
               gguf_find_tensor(g,"selector_hidden.weight")<0||gguf_find_tensor(g,"markov_w1.weight")>=0)
                m.reason="не DFlash2 35B";
            // Only structured metadata or an exact pinned digest can change the tap.
            // General names, comments, paths and unrelated fields are not selectors.
            for(auto key:{"dflash.target_feature","dflash.target_feature_type","dflash.feature_type",
                          "dflash.target_feature_source","dflash.target_tap"}){
                if(gguf_find_key(g,key)<0)continue;
                const auto raw=str(key);
                std::string tap;
                if(raw=="hc_mean"||raw=="hc_stream_mean")tap="hc_mean";
                else if(raw=="attn_mix"||raw=="hc_mixed")tap="attn_mix";
                if(tap.empty()||(!m.tap.empty()&&m.tap!=tap)){m.reason="источник";break;}
                m.tap=tap;m.origin="gguf";
            }
            if(m.tap.empty()){m.tap="attn_mix";m.origin="default";}
            const auto k=gguf_find_key(g,"dflash.target_layers");
            if(k<0||gguf_get_kv_type(g,k)!=GGUF_TYPE_ARRAY||gguf_get_arr_n(g,k)!=5||
               (gguf_get_arr_type(g,k)!=GGUF_TYPE_INT32&&gguf_get_arr_type(g,k)!=GGUF_TYPE_UINT32)){
                m.reason="слои";
            }else{
                uint32_t lids[5];
                std::memcpy(lids,gguf_get_arr_data(g,k),sizeof lids);
                for(unsigned i=0;i<5;++i)if(lids[i]!=20+4*i)m.reason="слои";
            }
            const auto window=gguf_find_key(g,"dflash.attention.sliding_window");
            if(window<0||gguf_get_kv_type(g,window)!=GGUF_TYPE_UINT32||gguf_get_val_u32(g,window)!=2048)
                m.reason="окно";
            const auto mask=gguf_find_key(g,"dflash.attention.causal");
            m.causal="unspecified";
            if(mask>=0){
                if(gguf_get_kv_type(g,mask)!=GGUF_TYPE_BOOL)m.reason="маска";
                else m.causal=gguf_get_val_bool(g,mask)?"true":"false";
            }
        }else if(str("general.type")!="adapter"||str("adapter.type")!="lora"||
                 str("general.architecture")!="qwen4exp")m.reason="тип или база";
        else{
            std::set<std::string> a,b;
            for(int64_t i=0;i<gguf_get_n_tensors(g);++i){
                std::string t=gguf_get_tensor_name(g,i);
                if(t.size()<=7){m.reason="тензор";break;}
                const auto suffix=t.substr(t.size()-7);
                t.resize(t.size()-7);
                if(suffix==".lora_a")a.insert(t);
                else if(suffix==".lora_b")b.insert(t);
                else {m.reason="тензор";break;}
                if(t.find(".ffn_gate_shexp.")!=std::string::npos||
                   t.find(".ffn_up_shexp.")!=std::string::npos)m.split=true;
            }
            if(a.empty()||a!=b||2*a.size()!=size_t(gguf_get_n_tensors(g)))m.reason="пары A/B";
            m.pairs=int(a.size());
        }
        modules.push_back(std::move(m));
    }
    bool overflow=false;
    void complete(bool swift){
        std::sort(modules.begin(),modules.end(),[](auto &a,auto &b){
            return a.draft!=b.draft?a.draft>b.draft:a.id<b.id;
        });
        defaults.assign(1+modules.size()*2,'0');
        std::string manifest="A3\n";
        int count=0,only=-1,preferred=-1;
        for(size_t i=0;i<modules.size();++i){
            auto &m=modules[i];
            if(!swift)m.reason="база";
            manifest+=(m.draft?"D":"L")+m.id+(m.reason.empty()?"+":"-")+(m.split?"s":"n")+
                      ":"+m.tap+":"+m.origin+":"+m.causal+"\n";
            if(m.draft&&!m.spine&&m.reason.empty()){
                ++count;only=int(i);
                if(m.control)preferred=int(i);
            }
        }
        if(preferred>=0)set(defaults,preferred,1);
        else if(count==1)set(defaults,only,1);
        catalog=hash(manifest);
    }
};
inline Inventory inventory;
// An FTP listing's gid is not proof of process group membership.
// Only the title writes directory entries. SSD13 lists sizes in kv/slots.
// sys and the archived profiles do not need FTP access at all.
using DirLog244 = void (*)(unsigned, const char *, int);
inline bool module_dir244(const std::string &path, bool fresh, unsigned part, DirLog244 report){
    const mode_t want=part==0 ? 0711 : part==2 ? 0700 : 0755;
    struct stat st{};
    report(part,"mkdir",0);
    if(::mkdir(path.c_str(),want)==0){
        report(part,"created",0);
        if(::stat(path.c_str(),&st)!=0){report(part,"stat_failed",errno);return false;}
        if(!S_ISDIR(st.st_mode)){report(part,"not_directory",0);return false;}
        if((st.st_mode&07777)==want){report(part,"ok",0);return true;}
        // A restrictive umask may have removed group bits.
    }else{
        const int err=errno;
        if(err!=EEXIST||fresh){report(part,"mkdir_failed",err);return false;}
    }
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    // Existing saved profiles from #54 are 0700. Do not follow links or
    // change the mode by pathname. A signed trial still requires fresh mkdir.
    report(part,"reopen",0);
    const int fd=::open(path.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if(fd<0){report(part,"open_failed",errno);return false;}
    const auto fail=[&](const char *why,int err){
        ::close(fd);
        report(part,why,err);
        return false;
    };
    if(::fstat(fd,&st)!=0)return fail("fstat_failed",errno);
    if(!S_ISDIR(st.st_mode))return fail("not_directory",0);
    const mode_t mode=st.st_mode&07777;
    if(mode!=want){
        const bool previous=part==0 ? mode==0710 : mode==0770;
        if(!previous && ((mode&0700)!=0700 || (mode&~want)!=0))return fail("unexpected_mode",0);
        if(want==0755 && !storage244::seal_payloads(path,st,part,report)){
            report(part,"kept_private",0);
            // A previously interrupted save must not block local startup.
            if(::fchmod(fd,0700)!=0)return fail("private_payload",errno);
            return ::close(fd)==0;
        }
        if(::fchmod(fd,want)!=0)return fail("share_failed",errno);
        if(::fstat(fd,&st)!=0)return fail("verify_failed",errno);
        if((st.st_mode&07777)!=want)return fail("mode_mismatch",0);
        report(part,"shared",0);
    }
    if(::close(fd)!=0){report(part,"close_failed",errno);return false;}
    report(part,"ok",0);
    return true;
#else
    report(part,"no_safe_reopen",0);return false;
#endif
}
inline bool bind(const std::string &s,bool on,const std::string &base,const std::string &session,bool full,DirLog244 report){
    if(!valid(s))return false;
    inventory.full_scan=full;
    // Re-check the active adapter sample before loading it. Never request
    // the complete stream here unless the resolved profile explicitly did.
    for(size_t i=0;i<modules.size();++i){
        auto &m=modules[i];
        if(!full&&(m.draft||!get(s,i)))continue;
        struct stat st{};
        std::string sample;
        if(::stat(m.path.c_str(),&st)||!S_ISREG(st.st_mode)||uint64_t(st.st_size)!=m.bytes)return false;
        const auto digest=inventory.fingerprint(m.path,st,m.draft?3:0,full,&sample);
        if(digest.empty()||sample!=m.sample)return false;
        if(full){
            if(m.pack_id&&digest!=m.id)return false;
            m.verified_sha=digest;
        }
    }
    selected=s;
    if(!trial.select(s,on))return false;
    // Structural identity and the selected sample set supplement the
    // profile key, even if somebody repacks under the same module ID.
    if(expert244::integrated||trial.test){
        trial.id+=":start-v1:"+inventory.seal+":"+inventory.main_sample;
        for(size_t i=0;i<modules.size();++i)if(get(s,i)&&(!modules[i].draft||on))
            trial.id+=":"+modules[i].sample+":"+modules[i].verified_sha;
    }
    trial.slot_stream_eligible=trial.persistent_agent=trial.warm_prefix=false;
    trial.saved_dflash=session.empty() && on && s[0]=='0' && !trial.separate &&
        !trial.spine && !trial.draft_sha.empty() && trial.tap_mode=="auto";
    if(!trial.test)return true;
    if(!session.empty())trial.id+="/"+session;
    if(!storage244::resolve(base,hash(trial.id),!session.empty(),trial.root)){
        report(0,"storage_conflict",0);return false;
    }
    unsigned part=0;
    for(const auto &path:{trial.root,trial.root+"/kv",trial.root+"/sys",trial.root+"/slots"}){
        if(!module_dir244(path,!session.empty(),part++,report))return false;
    }
    trial.warm_prefix=session.empty() && on && s[0]=='0' &&
        trial.draft_sha==agention_q4km_sha &&
        trial.tap_mode=="auto" && !trial.separate && !trial.mean && !trial.spine &&
        trial.prefix_adapters(s);
    trial.persistent_agent=trial.warm_prefix && trial.adapters.empty();
    // select() includes adapter identities, weights and the enabled draft in the
    // profile key. Temporary trials must never borrow a saved profile's state.
    trial.slot_stream_eligible=session.empty() &&
        (trial.persistent_agent || !trial.adapters.empty());
    return true;
}
}
