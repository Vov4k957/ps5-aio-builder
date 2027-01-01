// Within ltrial. Check the same canonical stream as packed_main.verify.
// The original shard, a temporary GGUF and the old sidecar are never opened.
// Run 53000253971 pins both this complete physical file and the canonical
// source selected by xl_profile(). Keep the latter for SSD, SD and the loader.
inline constexpr char full01_physical68[]=
    "30fe4495bae1ccd057f68736d90ad2e2319df5bff96b0ea3ac4a8ddec17fea14";
inline bool physical68(std::FILE *f,const std::string &name,const std::string &sample,
                       const std::string &header,uint64_t total,std::vector<unsigned char>&buf,
                       const char *expected){
    Scan68 disk;
    if(header.size()>=total||buf.empty()||!disk.begin(f,name,1,total,sample)||
       std::fseek(f,long(header.size()),SEEK_SET))return false;
    sha256_t h;sha256_init(&h);
    const auto feed=[&](const unsigned char *p,size_t n){
        const auto start=Inventory::now_us();
        startup244::update(&h,p,n);
        disk.add(p,n);
        inventory.hash_us+=Inventory::now_us()-start;
    };
    feed(reinterpret_cast<const unsigned char*>(header.data()),header.size());
    for(uint64_t left=total-header.size();left;){
        const auto n=std::min<uint64_t>(buf.size(),left);
        const auto start=Inventory::now_us();
        if(std::fread(buf.data(),1,n,f)!=n)return false;
        inventory.read_us+=Inventory::now_us()-start;
        feed(buf.data(),n);
        left-=n;
    }
    return std::fgetc(f)==EOF&&!std::ferror(f)&&finish(h)==expected&&disk.finish(f);
}
inline bool verify_main244(const std::string &name,const std::string &ple){
    using namespace expert244;
    static_assert(GGML_TYPE_IQ2_S==22 && GGML_TYPE_IQ3_XXS==18 && GGML_TYPE_IQ3_S==21 &&
                  GGML_TYPE_IQ4_XS==23 && GGML_TYPE_Q4_K==12 && GGML_TYPE_IQ4_NL==20);
    using Meta=std::unique_ptr<gguf_context,decltype(&gguf_free)>;
    using File=std::unique_ptr<std::FILE,decltype(&std::fclose)>;
    static_assert(sizeof(long)>=8,"64-bit package offsets required");
    struct stat st{},table{};
    if(::stat(name.c_str(),&st)||!S_ISREG(st.st_mode)||st.st_size<=0||
       ::stat(ple.c_str(),&table)||!S_ISREG(table.st_mode)||table.st_size<=0)return false;
    Main244 m;
    m.bytes=uint64_t(st.st_size);
    IQ4Original whole;
    constexpr size_t limit=64u<<20;
    if(!known_size(m.bytes)||uint64_t(table.st_size)!=whole.table_header+whole.ple_bytes)return false;
    File f(std::fopen(name.c_str(),"rb"),std::fclose);
    std::string raw(data_start,'\0');
    if(!f||std::fread(raw.data(),1,raw.size(),f.get())!=raw.size())return false;
    Meta packed(gguf_init_from_buffer(raw.data(),raw.size(),{true,nullptr}),gguf_free);
    Meta second(gguf_init_from_file(ple.c_str(),{true,nullptr}),gguf_free);
    auto *g=packed.get(),*t=second.get();
    if(!g||!t||gguf_get_version(g)!=3||gguf_get_n_tensors(g)!=911||
       gguf_get_version(t)!=3||gguf_get_n_tensors(t)!=1||gguf_find_tensor(t,"per_layer_token_embd.weight")!=0||
       gguf_get_data_offset(t)>uint64_t(table.st_size)||
       gguf_get_tensor_size(t,0)>uint64_t(table.st_size)-gguf_get_data_offset(t))return false;
    const auto *pe=gguf_get_tensor_ne(t,0);
    if(!pe||!ple_shape(uint64_t(table.st_size),gguf_get_data_offset(t),gguf_get_tensor_offset(t,0),
                      gguf_get_tensor_size(t,0),unsigned(gguf_get_tensor_type(t,0)),pe[0],pe[1],pe[2],pe[3]))return false;
    m.data=gguf_get_data_offset(g);
    if(m.data!=data_start||m.data>=limit||m.data%4096)return false;
    const auto text=[&](const char *key){
        const auto i=gguf_find_key(g,key);
        return i>=0&&gguf_get_kv_type(g,i)==GGUF_TYPE_STRING?
            std::string(gguf_get_val_str(g,i)):std::string{};
    };
    const auto dir=gguf_find_key(g,"ps5lm.source_directory");
    const auto nk=gguf_get_n_kv(g);
    m.source_hash=text("ps5lm.source_sha256");
    const auto &source_hash=m.source_hash;
    if(nk<=5||dir!=nk-2||gguf_get_kv_type(g,nk-1)!=GGUF_TYPE_STRING||
       text("ps5lm.pad").size()>=4096||text("ps5lm.pad").find_first_not_of('.')!=std::string::npos||
       gguf_get_kv_type(g,dir)!=GGUF_TYPE_ARRAY||
       gguf_get_arr_type(g,dir)!=GGUF_TYPE_UINT8||!gguf_get_arr_n(g,dir)||
       gguf_get_arr_n(g,dir)>m.data||gguf_find_key(g,"ps5lm.pad")!=nk-1||
       gguf_find_key(g,"ps5lm.source_architecture")!=nk-5||
       gguf_find_key(g,"ps5lm.source_sha256")!=nk-4||gguf_find_key(g,"ps5lm.layout")!=nk-3||
       text("general.architecture")!="ps5lm-swift-packed"||
       text("ps5lm.source_architecture")!="qwen4exp"||
       source_hash.size()!=64||source_hash.find_first_not_of(hex)!=std::string::npos||
       text("ps5lm.layout")!="v1:gate,up,down:256:identity")return false;
    const auto str=[](const std::string &s){
        const uint64_t n=s.size();
        return std::string(reinterpret_cast<const char*>(&n),8)+s;
    };
    const auto key=str("ps5lm.source_architecture");
    const auto type=std::string("\x08\0\0\0",4);
    const auto arch=str("general.architecture")+type;
    const auto old=arch+str("ps5lm-swift-packed");
    const auto cut=raw.find(key+type+str("qwen4exp"));
    const auto at=raw.find(old);
    if(cut==std::string::npos||at==std::string::npos||at<24||at+old.size()>cut)return false;
    m.logical=raw.substr(0,cut);
    m.logical.replace(at,old.size(),arch+str("qwen4exp"));
    const uint64_t count=nk-5;
    std::memcpy(m.logical.data()+16,&count,8);
    m.logical.append(static_cast<const char*>(gguf_get_arr_data(g,dir)),gguf_get_arr_n(g,dir));
    if(m.logical.size()>=limit)return false;
    const auto packed_head=hash(raw);
    // Size is a prefilter only. Authenticate the two different XL directories
    // before consulting inventory. IQ4 still reconstructs its one-file parent.
    if(m.bytes==whole.packed_size){
        if(!whole.headers(m.logical,ple))return false;
        m.layout=iq4_xs;
    }else{
        if(!whole.table_header_ok(ple))return false;
        if(m.bytes==iq2_bytes){
            if(source_hash!=iq2_hash)return false;
            m.layout=iq2_s;
        }else{
            const auto *approved=xl_profile(m.bytes,source_hash,packed_head,hash(m.logical));
            if(!approved)return false;
            m.layout=*approved;
        }
    }
    const auto &layout=m.layout;
    const auto source_bytes=layout.source_bytes;
    if(m.bytes<=source_bytes||m.bytes>source_bytes+limit||
       m.bytes-m.data!=source_bytes-m.logical.size())return false;
    std::string table_stamp;
    if(layout.iq4()){
        table_stamp=":iq4-whole-v1:"+hash(ple)+":"+std::to_string(table.st_mtime);
    }else if(layout.xl()){
        table_stamp=":q2xl-v1:@PLE_SHA@:"+hash(ple)+":"+std::to_string(table.st_mtime);
    }
    Meta original_meta(gguf_init_from_buffer(m.logical.data(),m.logical.size(),{true,nullptr}),gguf_free);
    auto *o=original_meta.get();
    if(!o||gguf_get_n_tensors(o)!=911||gguf_get_data_offset(o)!=m.logical.size())return false;

    // Check geometry and identity independently of any cached content receipt.
    std::map<uint64_t,std::pair<unsigned,unsigned>> routed;
    uint64_t cursor=0;
    for(unsigned il=0;il<40;++il)for(unsigned p=0;p<3;++p){
        const std::string n="blk."+std::to_string(il)+".ffn_"+(p==0?"gate":p==1?"up":"down")+"_exps.weight";
        const auto i=gguf_find_tensor(o,n.c_str());
        const auto j=gguf_find_tensor(g,("ps5lm."+n).c_str());
        const auto width=layout.width(il,p),len=width*256;
        if(i<0||j!=int(il*3+p)||unsigned(gguf_get_tensor_type(o,i))!=layout.kind(il,p)||gguf_get_tensor_size(o,i)!=len||
           gguf_get_tensor_type(g,j)!=GGML_TYPE_I8||gguf_get_tensor_offset(g,j)!=cursor||
           gguf_get_tensor_size(g,j)!=len||gguf_get_tensor_ne(g,j)[0]!=int64_t(len))return false;
        // IQ4 and XL use their authenticated original directories. In the
        // Unsloth directory down matrices need not be adjacent to gate/up.
        const auto off=gguf_get_tensor_offset(o,i);
        if(off>source_bytes-m.logical.size()-len)return false;
        m.original[il][p]=m.logical.size()+off;
        if(layout.profile==Profile244::iq2&&m.original[il][p]!=iq2_offsets[il][p])return false;
        const auto *ne=gguf_get_tensor_ne(o,i);
        if(ne[0]!=(p==2?512:2048)||ne[1]!=(p==2?2048:512)||ne[2]!=256||ne[3]!=1)return false;
        routed.emplace(m.original[il][p],std::make_pair(il,p));
        cursor+=len;
    }
    if(cursor!=layout.payload_bytes||routed.size()!=120)return false;
    std::vector<unsigned char> buf(1u<<20);
    const auto read_at=[&](uint64_t off,size_t n){
        return off<=m.bytes && n<=m.bytes-off && n<=buf.size() &&
            !std::fseek(f.get(),long(off),SEEK_SET)&&std::fread(buf.data(),1,n,f.get())==n;
    };
    if(!read_at(m.bytes-65536,65536))return false;
    const auto stamp=hash("swift-main-v1:"+inventory.seal+":"+hash(name)+":"+
        std::to_string(st.st_mtime)+":"+std::to_string(m.bytes)+":"+packed_head+
        hash(std::string(reinterpret_cast<char*>(buf.data()),65536))+table_stamp);
    const auto saved=inventory.before.find(stamp);
    const bool scan=inventory.full_scan||inventory.seal.empty()||
        saved==inventory.before.end()||saved->second!=source_hash;
    const bool physical=layout.profile==Profile244::ud35_full01;
    sha256_t digest;
    if(scan){
        if(layout.iq4()&&!whole.begin(m.logical,gguf_get_arr_n(g,dir)))return false;
        if(layout.xl()){
            // A fresh inventory has no receipts, including on a forced rescan.
            Inventory fresh;
            if(fresh.fingerprint(ple,table,2)!="@PLE_SHA@")return false;
            inventory.read_us+=fresh.read_us;
            inventory.hash_us+=fresh.hash_us;
        }
        if(!physical){
            sha256_init(&digest);
            startup244::update(&digest,reinterpret_cast<const unsigned char*>(m.logical.data()),m.logical.size());
        }
    }
    const auto feed=[&](uint64_t off,uint64_t n){
        if(!scan||physical)return true;
        while(n){
            const auto part=std::min<uint64_t>(n,buf.size());
            const auto start=Inventory::now_us();
            if(!read_at(off,part))return false;
            const auto loaded=Inventory::now_us();
            startup244::update(&digest,buf.data(),part);
            if(layout.iq4())startup244::update(&whole.digest,buf.data(),part);
            inventory.read_us+=loaded-start;
            inventory.hash_us+=Inventory::now_us()-loaded;
            off+=part;n-=part;
        }
        return true;
    };
    uint64_t logical=m.logical.size();
    for(int i=0;i<911;++i){
        const std::string n=gguf_get_tensor_name(o,i);
        if(logical!=m.logical.size()+gguf_get_tensor_offset(o,i))return false;
        if(scan&&layout.iq4()&&logical==m.logical.size()+whole.offset&&!whole.insert(ple,buf))return false;
        const uint64_t size=(gguf_get_tensor_size(o,i)+31ULL)&~31ULL;
        if(!size||size>source_bytes-logical)return false;
        const auto it=routed.find(logical);
        if(it!=routed.end()){
            const auto [il,p]=it->second;
            const auto first=m.data+layout.base(il,p),step=layout.stride(il),width=layout.width(il,p);
            if(first%4096||step%4096||width%4096||first+255*step+width>m.data+layout.payload_bytes)return false;
            for(unsigned e=0;e<256;++e)
                if(!feed(first+e*step,width))return false;
        }else{
            const auto j=gguf_find_tensor(g,n.c_str());
            if(j<120||gguf_get_tensor_offset(g,j)!=cursor||
               gguf_get_tensor_type(o,i)!=gguf_get_tensor_type(g,j)||
               gguf_get_tensor_size(o,i)!=gguf_get_tensor_size(g,j)||
               std::memcmp(gguf_get_tensor_ne(o,i),gguf_get_tensor_ne(g,j),4*sizeof(int64_t))||
               !feed(m.data+cursor,size))return false;
            m.regular.emplace(n,m.data+cursor);
            cursor+=size;
        }
        logical+=size;
    }
    if(logical!=source_bytes||cursor+m.data!=m.bytes||m.regular.size()!=791)return false;
    if(scan){
        if(physical){
            if(!physical68(f.get(),name,sampled244,raw,m.bytes,buf,full01_physical68))return false;
        }else if(finish(digest)!=source_hash||(layout.iq4()&&!whole.verified()))return false;
        ++inventory.hashed;
        inventory.main_bytes=physical?m.bytes:source_bytes;
        inventory.ple_bytes=(layout.iq4()||layout.xl())?uint64_t(table.st_size):0;
        inventory.scan_bytes+=inventory.main_bytes+inventory.ple_bytes;
    }
    else ++inventory.reused;
    if(!inventory.seal.empty())inventory.after[stamp]=source_hash;
    main244=std::move(m);
    source_path=name;
    ple_path=ple;
    integrated=true;
    return true;
}
