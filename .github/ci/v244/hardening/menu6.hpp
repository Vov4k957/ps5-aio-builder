// SPDX-License-Identifier: GPL-3.0-or-later
// Shared by the two isolated executables. No client-supplied path.
#pragma once
#ifndef PS5LM_MENU6_HPP
#define PS5LM_MENU6_HPP
#include <algorithm>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <vector>
#include <string>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
namespace menu6 {
using J=nlohmann::json;
using std::string;
using Hash=string(*)(const string&);
inline bool hx(const string& s,size_t n=64){
    return s.size()==n && s.find_first_not_of("0123456789abcdef")==string::npos;
}
inline bool dec(const string& s){
    return !s.empty() && s.size()<=19 && s.front()!='0' && s.find_first_not_of("0123456789")==string::npos;
}
inline string small(const string& path,size_t limit){
    std::ifstream in(path,std::ios::binary|std::ios::ate);
    auto n=in?std::streamoff(in.tellg()):0;
    if(n<=0 || size_t(n)>limit || !in.seekg(0))return {};
    string s(size_t(n),'\0');
    return in.read(s.data(),n) && in.peek()==EOF?s:string{};
}
inline string retained(const string& id){
    if(!hx(id))return {};
#if defined(_WIN32) && defined(PS5LM_RECEIPT_HOST)
    return small("retained.png",4194304);
#elif defined(_WIN32)
    return {};
#else
    string path="/data/PS5LM/klein/retained/"+id+".png";
    int fd=::open(path.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return {};
    struct stat st{};
    bool ok=!::fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_nlink==1 &&
        st.st_uid==::geteuid() && (st.st_mode&07777)==0600 && st.st_size>=45 && st.st_size<=4194304;
    string data(ok?size_t(st.st_size):0,'\0');
    size_t n=0;
    while(ok && n<data.size()){
        auto r=::read(fd,data.data()+n,data.size()-n);
        if(r<0 && errno==EINTR)continue;
        if(r<=0){ok=false;break;}
        n+=size_t(r);
    }
    char extra;
    ok=ok && !::read(fd,&extra,1);
    if(::close(fd) || !ok)return {};
    return data;
#endif
}
inline bool current(const string& root,const J& x,Hash hash){
    if(!x.is_object())return false;
    auto raw=small(root+"/klein.json",2048);
    return !raw.empty() && hash(raw)==x.at("descriptor_sha256").get<string>() &&
        small(root+"/ps5lm-pack.id",41)=="PS5LM13\n"+x.at("pack_id").get<string>()+"\n";
}

// A read-only equivalent of the editor's previous, fixed directory policy.
// No path, filenames, title list or timestamps cross the HTTP boundary.
// A partial listing cannot satisfy the policy. Never walk model directories.
namespace admission {
namespace fs=std::filesystem;
#if defined(PS5LM_RECEIPT_HOST) || defined(SD2_KV_HOST_TEST)
inline constexpr const char* root="admission-fixture";
#else
inline constexpr const char* root="";
#endif
using Names=std::vector<string>;
inline bool directory(const string& dir,Names& names){
    std::error_code ec;
    if(!fs::is_directory(fs::symlink_status(dir,ec)) || ec)return false;
    fs::directory_iterator it(dir,ec),end;
    for(;!ec && it!=end;it.increment(ec)){
        auto leaf=it->path().filename().string();
        if(names.size()>=256 || leaf.empty() || leaf.size()>255 ||
           leaf=="." || leaf==".." || leaf.find_first_of("/\\")!=string::npos)return false;
        names.push_back(leaf);
    }
    if(ec)return false;
    std::sort(names.begin(),names.end());
    return std::adjacent_find(names.begin(),names.end())==names.end();
}
inline bool file(const string& path,struct stat& st){
    std::error_code ec;
    return fs::is_regular_file(fs::symlink_status(path,ec)) && !ec && !::stat(path.c_str(),&st) &&
        S_ISREG(st.st_mode) && st.st_size>=0;
}
inline bool commands(const string& path,bool child=false){
    Names names;
    if(!directory(path,names))return false;
    for(auto& n:names){
        for(auto key:{"load","unload","fetch","memory","choice","model-choice.txt","link-settings.cmd",
                      "quit","stop","restart","reload","cancel","load.txt","quit.txt","sweep15.cmd"})
            if(n==key)return false;
        if(!child){
            for(auto key:{"link-sd1.go","model.txt","text-only","link-sd1.confirm","link-settings.ask"})
                if(n==key)return false;
            if(n=="klein" && !commands(path+"/klein",true))return false;
        }
        auto ext=n.rfind('.');
        if(ext!=string::npos)for(auto suffix:{".tmp",".new",".part",".partial"})
            if(n.compare(ext,string::npos,suffix)==0)return false;
    }
    return true;
}
inline J titles(const J& pkg,Hash hash){
    const string dir=string(root)+"/mnt/sandbox";
    const string mine="PPSA99575_000";
    Names names;
    if(!directory(dir,names))return nullptr;
    bool found=false;
    for(auto& n:names){
        if(n==mine){found=true;continue;}
        if(n.rfind("NPXS",0)==0)continue;
        // Include legacy PS4 title IDs and additional instances of this title.
        if(n.rfind("PPSA",0)==0 || n.rfind("CUSA",0)==0 || n.rfind("PA",0)==0 ||
           n.rfind("PC",0)==0 || (n.size()>=10 && n[9]=='_' &&
           n.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ")==4 &&
           n.find_first_not_of("0123456789",4)==9))return false;
    }
    std::error_code ec;
    if(!found || !fs::is_directory(fs::symlink_status(dir+"/"+mine,ec)) || ec ||
       !current(dir+"/"+mine+"/app0",pkg,hash))return nullptr;
    return true;
}
// app.pkg is stat'ed, never opened. Fingerprint the install and the two
// longstanding BGFT tasks so the client can compare across LoadExec.
inline J installer(string& stamp,Hash hash){
    const string app=string(root)+"/user/app/PPSA99575",tasks=string(root)+"/user/bgft/task";
    Names names,ids;
    if(!directory(app,names) || !directory(tasks,ids))return nullptr;
    if(ids.size()!=2)return false;
    bool pkg=false;
    string rows;
    auto add=[&](const string& leaf,const struct stat& s){
        rows+=std::to_string(leaf.size())+":"+leaf+"|"+std::to_string(s.st_ino)+"|"+
              std::to_string(s.st_size)+"|"+std::to_string(s.st_mtime)+"|"+std::to_string(s.st_ctime)+"\n";
    };
    for(auto& n:names){
        struct stat s{};
        const auto path=app+"/"+n;
        std::error_code ec;
        if(!fs::is_directory(fs::symlink_status(path,ec)) || ec){
            if(!file(path,s))return nullptr;
            if(n=="app.pkg")pkg=s.st_size>0;
        }else if(::stat(path.c_str(),&s))return nullptr;
        add(n,s);
    }
    auto now=std::time(nullptr);
    if(!pkg || now<=600)return nullptr;
    for(auto& id:ids){
        if(id.size()!=8 || id.find_first_not_of("0123456789abcdefABCDEF")!=string::npos)return false;
        Names children;
        if(!directory(tasks+"/"+id,children) || children.empty())return nullptr;
        for(auto& n:children){
            if(n.size()<5 || n.compare(n.size()-4,4,".pdb"))return false;
            struct stat s{};
            if(!file(tasks+"/"+id+"/"+n,s) || s.st_mtime<=0)return nullptr;
            if(s.st_size>=4096 || s.st_mtime>=now-600)return false;
            add(id+"/"+n,s);
        }
    }
    stamp=hash(rows);
    return hx(stamp)?J(true):J(nullptr);
}
inline string inspect(J& a,const J& pkg,Hash hash){
    a["external_scope"]="ps5lm-editor-fs-v1";
    a["external_admission_verified"]=false;
    a["installer_idle"]=nullptr;a["foreign_title_absent"]=nullptr;
    a["install_snapshot"]=nullptr;a["lm_settings_sha256"]=nullptr;
    bool clear=false,settings=false;
    string stamp;
    try{
        if(a.at("mount_current")==true && hash && pkg.is_object()){
            const string data=string(root)+"/data/PS5LM";
            clear=commands(data);
            struct stat info{};
            const auto path=data+"/settings.json";
            const auto raw=file(path,info)?small(path,65536):string{};
            if(!raw.empty()){
                const auto digest=hash(raw);
                a["lm_settings_sha256"]=digest;
                settings=hx(digest) && (a.at("engine")=="sd" || a.at("settings_sha256")==digest);
            }
            a["foreign_title_absent"]=titles(pkg,hash);
            a["installer_idle"]=installer(stamp,hash);
            if(a["installer_idle"]==true)a["install_snapshot"]=stamp;
            a["external_admission_verified"]=a["foreign_title_absent"]==true && a["installer_idle"]==true;
        }
    }catch(...){clear=false;settings=false;}
    a["pending_clear"]=a.at("pending_clear")==true && clear;
    a["profile_writes_idle"]=a.at("profile_writes_idle")==true && clear && settings;
    if(!clear || !settings || a["external_admission_verified"]!=true)return {};
    return stamp;
}
} // namespace admission

// Direct never promotes a size match to a verified digest. Only these
// four fixed paths may have a null SHA. No paths come from a client.
struct Component {const char *path,*role,*type;uint64_t bytes;};
inline constexpr Component components[]={
    {"models/diffusion_models/aisha_nsfw_beta_v9_6_distilled_bf16.safetensors","diffusion-model","BF16",18157185168ULL},
    {"models/text_encoders/Qwen_Qwen3-8B-Q8_0.gguf","llm","Q8_0",8709518880ULL},
    {"models/vae/flux2-vae.safetensors","vae","F32",336211292ULL},
    {"loras/sd/FLUX2_KLEIN_UNLOCKED_V2.safetensors","sd-lora","SAFETENSORS",331378000ULL}
};
inline bool direct_weight(const string& name,const J& row){
    for(const auto& c:components)if(name==c.path){
        const bool adapter=string(c.role)=="sd-lora";
        return row.is_object() && row.size()==(adapter?5:4) &&
            row.contains("role") && row.at("role")==c.role &&
            row.contains("bytes") && row.at("bytes").is_number_unsigned() && row.at("bytes")==c.bytes &&
            row.contains("stored_type") && row.at("stored_type")==c.type &&
            row.contains("sha256") && row.at("sha256").is_null() &&
            (!adapter || (row.contains("family") && row.at("family")=="FLUX.2 Klein 9B"));
    }
    return false;
}
inline bool release(const string& version,const string& title){
    if(version.size()!=10 || version.compare(0,3,"01.") || version[6]!='.' ||
       version.substr(3,3).find_first_not_of("0123456789")!=string::npos ||
       version.substr(7).find_first_not_of("0123456789")!=string::npos)return false;
    const int number=49+std::stoi(version.substr(3,3)),retry=1+std::stoi(version.substr(7));
    return number>=61 && title=="PS5 LM v"+std::to_string(number)+(retry==1?"":".r"+std::to_string(retry));
}

// Validate metadata once. Numbers for weights are declarations checked
// against file sizes. Never touch the contents of any model file.
inline J package(const string& root,const string& pack,const string& identity,
                 const string& run,const string& engine,Hash hash){
    try{
        if(!hx(pack,32) || pack==string(32,'0') || !hx(identity,128) || !dec(run) || (engine!="lm" && engine!="sd"))return nullptr;
        auto raw=small(root+"/klein.json",2048);
        auto d=J::parse(raw);
        auto inventory=small(root+"/ps5sd-inventory.json",2u<<20);
        if(d.size()!=15 || d.at("protocol")!="SD2-K1" || d.at("web_ui")!="sd-web-v1" ||
           d.at("mode")!="direct" || d.at("handoff")!="sd-klein-v3" || d.at("headless")!=true ||
           !d.at("webm").is_boolean() ||
           d.at("profile")!="aisha-9.6-prototype-lora" ||
           d.at("preset")!="aisha-v9-6-distilled-bf16-ssd-512" || d.at("cache_abi")!="SD2-K1-direct-v1" ||
           !d.at("approval_sha256").is_null() || !hx(d.at("radv_sha256")) || d.at("pack_id")!=pack ||
           d.at("inventory_sha256")!=hash(inventory))return nullptr;
        auto inv=J::parse(inventory);
        if(inv.at("pack_id")!=pack || inv.size()!=5 || inv.at("schema")!=2 || inv.at("mode")!="direct" ||
           inv.at("profile")!=d.at("profile"))return nullptr;
        auto& files=inv.at("files");
        const auto& bins=d.at("sha256");
        if(bins.size()!=3 || bins.at("eboot.bin")==bins.at("klein.bin"))return nullptr;
        for(auto name:{"eboot.bin","klein.bin","sce_module/libc.prx"}){
            struct stat st{};
            if(!hx(bins.at(name)) || files.at(name).at("sha256")!=bins.at(name) ||
               ::stat((root+"/"+name).c_str(),&st) || !S_ISREG(st.st_mode) || st.st_size<=0 ||
               files.at(name).at("bytes")!=st.st_size)return nullptr;
        }
        auto read=[&](const string& name,size_t limit){
            auto data=small(root+"/"+name,limit);
            if(data.empty() || files.at(name).at("bytes")!=data.size() ||
               files.at(name).at("sha256")!=hash(data))return string{};
            return data;
        };
        auto param=J::parse(read("sce_sys/param.json",65536));
        auto title=param.at("localizedParameters").at("en-US").at("titleName").get<string>();
        if(param.at("titleId")!="PPSA99575" || param.at("masterVersion")!="01.00" ||
           param.at("contentId")!="UP9000-PPSA99575_00-PS5LMVULKAN00001" ||
           !release(param.at("contentVersion").get<string>(),title))return nullptr;
        const string default_lora="sd/FLUX2_KLEIN_UNLOCKED_V2.safetensors";
        J presets,roles,adapters=J::array();
        const string preset=d.at("preset");
        for(string key:{"model","settings","preset"}){
            string file=key=="model"?"klein/model.txt":key=="settings"?"klein/settings.json":
                "klein/presets/"+preset+".txt";
            auto data=read(file,16384);
            if(data.empty() || (key=="model" && data!=preset+"\n") ||
               (key=="settings" && hash(data)!=d.at("settings_sha256").get<string>()))return nullptr;
            presets[key]={{"bytes",data.size()},{"sha256",hash(data)}};
        }
        if(!files.is_object())return nullptr;
        for(auto it=files.begin();it!=files.end();++it){
            const auto& row=it.value();
            if(!row.is_object())return nullptr;
            if(row.contains("role") || !it.key().rfind("models/",0) || !it.key().rfind("loras/",0)){
                if(!direct_weight(it.key(),row))return nullptr;
            }else if(row.size()!=2 || !hx(row.at("sha256")) || !row.at("bytes").is_number_unsigned())return nullptr;
        }
        for(const auto& c:components){
            const auto& row=files.at(c.path);
            struct stat st{};
            if(!direct_weight(c.path,row) || !admission::file(root+"/"+c.path,st) ||
               uint64_t(st.st_size)!=c.bytes)return nullptr;
            if(row.at("role")=="sd-lora")
                adapters.push_back({{"path",default_lora},{"role",c.role},{"family",row.at("family")},
                    {"bytes",c.bytes},{"sha256",nullptr}});
            else roles[c.role]={{"stored_type",c.type},{"bytes",c.bytes}};
        }
        J out={{"schema","ps5lm-package-v2"},{"engine",engine},{"run",run},{"visit",nullptr},
            {"source_run",nullptr},{"title_id",param.at("titleId")},{"content_version",param.at("contentVersion")},
            {"title_name",title},{"pack_id",pack},{"package_hash",identity},{"descriptor_sha256",hash(raw)},
            {"descriptor",d},{"inventory_sha256",d.at("inventory_sha256")},{"components",roles},{"preset_files",presets},
            {"verified",{{"mount_marker",true},{"descriptor_digest",true},{"inventory_digest",true},
                         {"preset_files",true},{"editor_self",nullptr},{"editor_self_visit",nullptr},{"weights_full",nullptr}}}};
        out["sdLoras"]={{"default", J::array({{{"path",default_lora},{"multiplier",1.0}}})},
                                  {"available",adapters}};
        return current(root,out,hash)?out:J(nullptr);
    }catch(...){return nullptr;}
}
// A private cell with this record is published only AFTER verified(SELF).
// The argument's hash covers both bearer verifiers without exporting them.
struct Visit {
    string argv_hash,visit,source,identity,descriptor,boot,binding,owner,ticket,edit,epoch,base,active,id;
    string run,sha,bytes;
    string wire()const{
        return "MV1|"+argv_hash+"|"+visit+"|"+source+"|"+identity+"|"+descriptor+"|"+boot+"|"+
            binding+"|"+owner+"|"+ticket+"|"+edit+"|"+epoch+"|"+base+"|"+active+"|"+id;
    }
    bool parse(const std::vector<string>& f,bool back,Hash hash){
        if(f.size()!=(back?18u:15u) || f[0]!="MV1")return false;
        argv_hash=f[1];visit=f[2];source=f[3];identity=f[4];descriptor=f[5];boot=f[6];
        binding=f[7];owner=f[8];ticket=f[9];edit=f[10];epoch=f[11];base=f[12];active=f[13];id=f[14];
        if(!hx(argv_hash) || !hx(visit,32) || !dec(source) || !hx(identity,128) || !hx(descriptor) ||
           !hx(boot) || !hx(epoch,32) || !hx(base,128) || !hx(active,128))return false;
        if(edit=="-"){
            if(binding!="-" || ticket!="-" || id!="-" || base!=active || (owner!="-" && !hx(owner,32)))return false;
        }else if(!hx(edit) || !hx(binding) || !hx(owner,32) || !hx(ticket,128) ||
                 id!=hash(visit+"|"+edit))return false;
        if(back){
            run=f[15];sha=f[16];bytes=f[17];
            if(!dec(run) || run==source || (!(sha=="-" && bytes=="0") &&
                !(edit!="-" && hx(sha) && dec(bytes) && bytes.size()<=7 && std::stoull(bytes)<=4194304)))return false;
        }
        return true;
    }
    bool attach(J& j)const{
        if(!j.is_object() || j.at("package_hash")!=identity || j.at("descriptor_sha256")!=descriptor)return false;
        j["visit"]=visit;j["source_run"]=source;
        j["verified"]["editor_self"]=true;j["verified"]["editor_self_visit"]=visit;
        return true;
    }
};
}
#endif
