// Within ltrial. Cached only for immutable title files under the current pack seal.
inline bool verify_experts244(const std::string &main_path,const std::string &path){
    using namespace expert244;
    struct stat a{},b{};
    if(::stat(path.c_str(),&b)||!S_ISREG(b.st_mode)||uint64_t(b.st_size)!=packed_bytes||
       ::stat(main_path.c_str(),&a)||!S_ISREG(a.st_mode)||uint64_t(a.st_size)!=source_bytes)return false;
    using File=std::unique_ptr<std::FILE,decltype(&std::fclose)>;
    File in(std::fopen(main_path.c_str(),"rb"),std::fclose),out(std::fopen(path.c_str(),"rb"),std::fclose);
    if(!in||!out)return false;
    static_assert(sizeof(long)>=8,"64-bit package offsets required");
    std::vector<unsigned char> data(1<<20),compare(1<<20);
    const auto sample=[&](std::FILE *f,std::string &key){
        if(std::fread(data.data(),1,65536,f)!=65536 || std::fseek(f,-65536L,SEEK_END)||
           std::fread(data.data()+65536,1,65536,f)!=65536 || std::fseek(f,0,SEEK_SET))return false;
        key+=hash(std::string(reinterpret_cast<char*>(data.data()),131072));
        return true;
    };
    std::string stamp="swift-experts/v1:"+inventory.seal+":"+std::to_string(a.st_mtime)+":"+
        std::to_string(b.st_mtime)+":"+hash(main_path)+hash(path);
    if(!sample(in.get(),stamp)||!sample(out.get(),stamp)||
       std::memcmp(data.data(),expert244::header,4096))return false;
    const auto key=hash(stamp);
    const auto remember=[&](){
        if(!inventory.seal.empty())inventory.after[key]=source_hash;
        expert244::path=path;
        expert244::source_path=main_path;
        return true;
    };
    const auto old=inventory.before.find(key);
    if(!inventory.full_scan&&!inventory.seal.empty()&&old!=inventory.before.end()&&old->second==source_hash)
        return remember();
    // Scan the first shard in physical order. Compare every projection with the
    // sidecar, independently of its producer. Never cache an interrupted pass.
    sha256_t digest;sha256_init(&digest);
    uint64_t pos=0;
    const auto read_to=[&](uint64_t end){
        if(end<pos||end>source_bytes)return false;
        while(pos<end){
            const auto n=std::min<uint64_t>(end-pos,data.size());
            if(std::fread(data.data(),1,n,in.get())!=n)return false;
            sha256_update(&digest,data.data(),n);
            pos+=n;
        }
        return true;
    };
    for(unsigned layer=0;layer<40;++layer)for(unsigned part:{2u,0u,1u}){
        if(!read_to(original[layer][part]))return false;
        const auto n=width(layer,part);
        for(unsigned id=0;id<256;++id){
            const auto off=expert244::base(layer,part)+id*stride(layer);
            if(!read_to(pos+n)||std::fseek(out.get(),long(off),SEEK_SET)||
               std::fread(compare.data(),1,n,out.get())!=n||
               std::memcmp(data.data(),compare.data(),n))return false;
        }
    }
    if(!read_to(source_bytes)||finish(digest)!=source_hash)return false;
    return remember();
}
