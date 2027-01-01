// Within identity232. One-way handoff between title scan and server creation.
// Never import a title receipt as an SSD checksum. Only a complete current
// byte stream can populate a row. No persistence or change to the disk ABI.
template<class H> struct Launch68 {
    struct Entry { Part part; Row row; U mode; std::string seal; };
    // Written on the startup thread, moved once by the server it starts.
    static inline std::vector<Entry> pending;
    static inline std::string scan_root,scan_id;
    static void reset(const std::string&root,const std::string&id){
        pending.clear();scan_root=root;scan_id=id;
    }
    std::vector<Entry> files;
    U pre_bytes=0,pre_us=0,joined_bytes=0,joined_files=0;
    bool pair_ready=false;
    static bool equal(const Part&a,const Part&b){
        return a.path==b.path && a.role==b.role && a.index==b.index;
    }
    static void put(std::vector<Entry>&v,const Entry&e){
        for(auto &old:v)if(equal(e.part,old.part)){old=e;return;}
        v.push_back(e);
    }
    // A changed file in this launch invalidates the load, never rebind it.
    int lookup(const Part&p,Row&r,const std::string&id,U mode)const{
        for(const auto &e:files)if(equal(e.part,p)){
            if(e.mode!=mode || e.seal!=id || !same(r,e.row))return -1;
            r.hash=e.row.hash;return 1;
        }
        return 0;
    }
    bool prepare(const std::vector<Part>&parts,const std::string&root,
                 const std::string&path,U mode,bool full){
        const auto start=clock_us();
        files.swap(pending);pending.clear();
        const auto id=marker(root);
        if(!scan_root.empty()&&(root!=scan_root||id!=scan_id))return false;
        std::vector<Row> old;
        if(!full&&!id.empty()&&!load<H>(path,mode,old,id))old.clear();
        for(const auto &p:parts){
            if(!member(p,root))return false;
            if(p.role<=2&&files.empty())continue; // keep the #67 warm gate
            Row r{};
            if(!inspect<H>(p,r))return false;
            const auto found=lookup(p,r,id,mode);
            if(found<0)return false;
            if(p.role<=2){pair_ready|=found>0;continue;}
            if(found)continue;
            // Do not touch the projector payload in text mode. A compatible
            // sealed row still has to pass the complete #67 decision later.
            bool known=false;
            for(const auto &prior:old)if(prior.role==r.role&&matches({r},{prior})){known=true;break;}
            if(known)continue;
            Row end{};
            if(!stream<H>(p,r,false)||!inspect<H>(p,end,nullptr,true)||!same(r,end))return false;
            put(files,{p,r,mode,id});pre_bytes+=r.bytes;
        }
        pre_us=clock_us()-start;
        return marker(root)==id;
    }
};

// Feed only physical file order. Reordered canonical Swift bytes are never
// an SSD key. The scanner controls the file and commits only after validation.
template<class H> struct Capture68 {
    H disk;
    Part part;
    Row row{};
    U bytes=0;
    std::string root,id;
    bool bound(std::FILE *f)const{
        struct stat st{};
        return f&&!::fstat(fileno(f),&st)&&S_ISREG(st.st_mode)&&U(st.st_size)==row.bytes&&
            (!row.inode||!st.st_ino||row.inode==U(st.st_ino))&&
            (!row.dev||!st.st_dev||row.dev==U(st.st_dev))&&
            (!row.seconds||!st.st_mtime||row.seconds==U(st.st_mtime));
    }
    bool begin(std::FILE *f,const std::string&name,U role,U size,const std::string&sample){
        const auto pos=name.rfind("/models/");
        if(pos==std::string::npos)return false;
        root=name.substr(0,pos);
        part={name,role,U(role==2)};
        if(!member(part,root)||!metadata244<H>(part,row)||row.bytes!=size)return false;
        row.sample244=digest<H>(sample.data(),sample.size());
        id=marker(root);
        return bound(f);
    }
    void add(const void*data,size_t n){disk.update(data,n);bytes+=n;}
    bool finish(std::FILE *f){
        Row end{};
        if(!bound(f)||bytes!=row.bytes||!inspect<H>(part,end,nullptr,true)||!same(row,end)||marker(root)!=id)return false;
        row.hash=disk.checksum();
        Launch68<H>::put(Launch68<H>::pending,{part,row,H::active_mode_tag(),id});
        return true;
    }
};
