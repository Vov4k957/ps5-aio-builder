// SPDX-License-Identifier: GPL-3.0-or-later
// Inserted in ps5lm_ssd after stream16. One transaction for the live
// sequence and both appendices. The final .bin is never passed to FTP.
struct SlotStream244 {
    void *handle=nullptr;
    static constexpr size_t capacity=64u*1024u;
    std::unique_ptr<char[]> buf;
    size_t used=0, bytes=0;
    bool ok=true;
    SlotStream244()=default;
    SlotStream244(const SlotStream244 &)=delete;
    SlotStream244 &operator=(const SlotStream244 &)=delete;
    ~SlotStream244(){ if(handle)stream16(&handle,3); }

    int begin(const std::string &part){
        buf.reset(new(std::nothrow) char[capacity]);
        if(!buf)return -1;
        const int port=stream16(&handle,0,part.c_str());
        if((port>0)!=(handle!=nullptr))return 0;
        return port;
    }
    bool send(const char *p,size_t n){
        if(!ok || !handle || stream16(&handle,1,nullptr,p,n)!=1)return ok=false;
        return true;
    }
    bool flush(){
        if(used && !send(buf.get(),used))return false;
        used=0;
        return ok;
    }
    // Coalesce metadata. Large tensor slabs pass through without an
    // additional allocation. Bound each call just like checkpoint transfer.
    bool write(const void *ptr,size_t n){
        if(!ok || !handle || (!ptr && n) || n>SIZE_MAX-bytes)return ok=false;
        auto p=static_cast<const char *>(ptr);
        bytes+=n;
        if(!n)return true;
        if(n>capacity-used && !flush())return false;
        while(n>=capacity){
            const size_t block=std::min(chunk15,n);
            if(!send(p,block))return false;
            p+=block;
            n-=block;
        }
        if(n)std::memcpy(buf.get()+used,p,n);
        used+=n;
        return true;
    }
    static bool sequence(const void *ptr,size_t n,void *user){
        return static_cast<SlotStream244 *>(user)->write(ptr,n);
    }
    bool commit(size_t target,size_t points,size_t draft){
        if(!target || target>bytes || points>bytes-target || draft!=bytes-target-points ||
           !flush() || !handle)return false;
        return stream16(&handle,2)==1;
    }
};

inline bool managed_name244(const std::string &name){
    return name.size()==41 && name.compare(37,4,".bin")==0 &&
        (name.compare(0,5,"a244-")==0 || name.compare(0,5,"qw13-")==0) &&
        name.find_first_not_of("0123456789abcdef",5)==37;
}

// Local writes keep the legacy seek and backpatch. On a strict stream the
// count is known in advance. Any missing point aborts the entire transaction.
struct Appendix244 {
    SlotStream244 *stream;
    std::ofstream local;
    uint64_t write_us=0;
    Appendix244(const std::string &path,std::ios::openmode mode,SlotStream244 *dst):stream(dst){
        if(!stream)local.open(path,mode);
    }
    explicit operator bool() const {return stream ? stream->ok : bool(local);}
    void write(const char *p,size_t n){
        const auto start=ps5lm13::us();
        if(stream)stream->write(p,n);
        else local.write(p,n);
        write_us+=ps5lm13::us()-start;
    }
    void close(){if(!stream)local.close();}
};

// One event per point, including early exits. Times are wall-clock us. The
// stream can buffer bytes; final flush/publication belong to slot_io244.
struct PointIO244 {
    const char *op;
    size_t index;
    const size_t &bytes;
    size_t initial;
    int64_t tokens=0;
    const char *result="failed";
    bool reused=false;
    uint64_t start=ps5lm13::us(),read_us=0,verify_us=0,write_us=0;

    PointIO244(const char *kind,size_t i,const size_t &counter)
        :op(kind),index(i),bytes(counter),initial(counter){}
    ~PointIO244(){
        const uint64_t elapsed=ps5lm13::us()-start;
        const uint64_t measured=read_us+verify_us+write_us;
        ps5lm13::log("slot_point244 op=%s index=%zu n=%lld bytes=%zu read_us=%llu verify_us=%llu prepare_us=%llu write_us=%llu reused=%d result=%s",
            op,index,(long long)tokens,bytes>=initial ? bytes-initial : 0,
            (unsigned long long)read_us,(unsigned long long)verify_us,
            (unsigned long long)(elapsed>=measured ? elapsed-measured : 0),
            (unsigned long long)write_us,int(reused),result);
    }
};

// Compare immutable, already owned cache data with a fully validated slot
// point. An identical token count or digest alone never authorizes reuse.
template<class C>
bool identical244(const Ticket &t,const C &c,bool paired){
#if defined(O_NOFOLLOW)
    if(t.state.load(std::memory_order_acquire)!=1 || !t.owns_file || t.cancelled() ||
       !t.hash || t.n13!=c.n_tokens || !t.sizes[0] || (t.sizes[1]!=0)!=paired ||
       t.sizes[0]!=c.data_tgt.size() || t.sizes[1]!=c.data_dft.size() ||
       t.sizes[2]!=c.data_spec.size())return false;
    constexpr size_t block=256u*1024u;
    std::unique_ptr<unsigned char[]> tmp(new(std::nothrow) unsigned char[block]);
    if(!tmp)return false;
    struct stat named{},held{};
    if(::stat(t.path.c_str(),&named)!=0 || !S_ISREG(named.st_mode) ||
       named.st_nlink>1 || named.st_size<=0 || uint64_t(named.st_size)!=t.bytes())return false;
    const int fd=::open(t.path.c_str(),O_RDONLY|O_NOFOLLOW);
    if(fd<0)return false;
    uint64_t hash=UINT64_C(14695981039346656037);
    const auto equal=[&](const auto &data){
        for(size_t off=0;off<data.size();){
            const auto n=::read(fd,tmp.get(),std::min(block,data.size()-off));
            if(n<=0 || std::memcmp(tmp.get(),data.data()+off,size_t(n))!=0)return false;
            hash=checksum(hash,tmp.get(),size_t(n));
            off+=size_t(n);
        }
        return true;
    };
    const bool same=::fstat(fd,&held)==0 && S_ISREG(held.st_mode) &&
        held.st_uid==named.st_uid && held.st_dev==named.st_dev && held.st_ino==named.st_ino &&
        held.st_nlink<=1 && (held.st_mode&07777)==0600 && held.st_size==named.st_size &&
        equal(c.data_tgt) && equal(c.data_dft) && equal(c.data_spec) &&
        ::read(fd,tmp.get(),1)==0 && hash==t.hash;
    return ::close(fd)==0 && same;
#else
    (void)t;(void)c;(void)paired;
    return false;
#endif
}
