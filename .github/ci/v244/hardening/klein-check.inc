// Check the mounted SELF against the descriptor pinned by this signed SD2
// request. The trusted title supplies all paths, never the client.
namespace klein244 {
inline bool read_checked(const std::string& path,const std::string& digest,
                         bool executable,std::string* payload=nullptr){
    if(!sd2::hex(digest,64))return false;
    int flags=O_RDONLY;
#ifdef _WIN32
    flags|=O_BINARY; // isolated host checks only
#else
    flags|=O_NOFOLLOW;
#endif
    const int fd=::open(path.c_str(),flags);
    if(fd<0)return false;
    struct stat before{},after{},path_stat{};
    bool ok=::fstat(fd,&before)==0 && S_ISREG(before.st_mode) && before.st_size>0 &&
            (!payload || before.st_size<=2048);
#ifndef _WIN32
    if(executable)ok=ok && (before.st_mode&07777)==0755 && ::access(path.c_str(),X_OK)==0;
#else
    (void)executable;
#endif
    sha256_t hash;
    sha256_init(&hash);
    std::vector<unsigned char> block(payload?2048:65536);
    uint64_t left=ok?uint64_t(before.st_size):0;
    while(ok && left){
        const auto n=::read(fd,block.data(),std::min<uint64_t>(block.size(),left));
        if(n<0 && errno==EINTR)continue;
        if(n<=0){ok=false;break;}
        sha256_update(&hash,block.data(),size_t(n));
        if(payload)payload->append(reinterpret_cast<const char*>(block.data()),size_t(n));
        left-=uint64_t(n);
    }
    if(ok)ok=!left && ::read(fd,block.data(),1)==0 && ::fstat(fd,&after)==0 &&
        ::stat(path.c_str(),&path_stat)==0 &&
        before.st_size==after.st_size && before.st_mtime==after.st_mtime &&
#ifndef _WIN32
        // MinGW reports a drive index for stat and zero for fstat.
        before.st_dev==path_stat.st_dev && before.st_ino==path_stat.st_ino &&
#endif
        before.st_mtime==path_stat.st_mtime &&
        before.st_mode==path_stat.st_mode && before.st_size==path_stat.st_size &&
        ltrial::finish(hash)==digest;
    return ::close(fd)==0 && ok;
}

inline bool verified(const std::string& root,const std::string& pack,const std::string& expected){
    std::string raw;
    if(!sd2::hex(pack,32) || !read_checked(root+"/klein.json",expected,false,&raw))return false;
    const auto j=nlohmann::json::parse(raw,nullptr,false);
    if(!j.is_object())return false;
    auto field=[](const nlohmann::json& obj,const char* key)->std::string{
        auto it=obj.find(key);
        return it!=obj.end() && it->is_string()?it->get<std::string>():std::string{};
    };
    const auto binaries=j.find("sha256");
    if(field(j,"protocol")!="SD2-K1" || field(j,"web_ui")!="sd-web-v1" || field(j,"handoff")!="sd-klein-v3" ||
       field(j,"pack_id")!=pack || field(j,"mode")!="direct" ||
       field(j,"cache_abi")!="SD2-K1-direct-v1" ||
       field(j,"profile")!="aisha-9.6-prototype-lora" ||
       field(j,"preset")!="aisha-v9-6-distilled-bf16-ssd-512" ||
       !j.contains("headless") || j.at("headless")!=true ||
       !j.contains("approval_sha256") || !j.at("approval_sha256").is_null() || !sd2::hex(field(j,"inventory_sha256"),64) ||
       binaries==j.end() || !binaries->is_object())return false;
    const auto self=field(*binaries,"klein.bin");
    return self!=field(*binaries,"eboot.bin") && read_checked(root+"/klein.bin",self,true);
}
} // namespace klein244
