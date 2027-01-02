// Inside link_settings::sd1. The SDK's *at wrappers reconstruct paths.
// The only authority is a boot-local, private kernel object, never a file.
// Each disk receipt has a single leaf under the fixed /data mount, no
// externally supplied name, no payload, and is never reopened or removed.
struct Cell {
    uint32_t state,size;
    char data[2048];
};
struct Store {
    Cell *cell=nullptr;
    int fd=-1,dir=-1;
    string boot;
    ~Store(){
        if(cell)::munmap(cell,sizeof(Cell));
        if(fd>=0)::close(fd);
        if(dir>=0)::close(dir);
    }
    bool open_store(bool create,bool kv=false,bool visit=false){
        struct timeval tv{};
        size_t size=sizeof tv;
        if(::sysctlbyname("kern.boottime",&tv,&size,nullptr,0) || size!=sizeof tv ||
           tv.tv_sec<=0 || tv.tv_usec<0 || tv.tv_usec>=1000000)return false;
        boot=ltrial::hash("PPSA99575|SD2|"+std::to_string(tv.tv_sec)+"|"+std::to_string(tv.tv_usec));
        const string key=visit?"/PPSA99575.sd2.visit.v1":kv?"/PPSA99575.sd2.base.v1":"/PPSA99575.sd2.v1";
        fd=::shm_open(key.c_str(),O_RDWR,0600);
        if(fd<0 && errno==ENOENT && create){
            fd=::shm_open(key.c_str(),O_RDWR|O_CREAT|O_EXCL,0600);
            if(fd<0 || ::ftruncate(fd,sizeof(Cell)))return false;
        }
        struct stat st{};
        if(fd<0 || ::fstat(fd,&st) || st.st_size!=off_t(sizeof(Cell)) ||
           (st.st_mode&07777)!=0600 || st.st_uid!=::geteuid())return false;
        void *ptr=::mmap(nullptr,sizeof(Cell),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
        if(ptr==MAP_FAILED || !ptr)return false;
        cell=static_cast<Cell*>(ptr);
        return true;
    }
    bool sync_root(){
        if(dir<0)dir=::open("/data",O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
        struct stat st{};
        return dir>=0 && !::fstat(dir,&st) && S_ISDIR(st.st_mode) && !::fsync(dir);
    }
    bool mark(const string& data,const string& stage){
        if(!sync_root())return false;
        const auto path="/data/.lm68-"+ltrial::hash(boot+"|"+stage+"|"+data);
        int f=::open(path.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        if(f<0)return false;
        struct stat st{};
        bool ok=!::fstat(f,&st) && S_ISREG(st.st_mode) && st.st_nlink==1 &&
            st.st_uid==::geteuid() && (st.st_mode&07777)==0600 && !::fsync(f);
        return !::close(f) && ok && !::fsync(dir);
    }
    bool available(){return cell && __atomic_load_n(&cell->state,__ATOMIC_ACQUIRE)==0;}
    bool move(uint32_t from,uint32_t to){
        return __atomic_compare_exchange_n(&cell->state,&from,to,false,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
    }
    bool reserve(const string& data){
        if(!cell || data.empty() || data.size()>sizeof cell->data || !move(0,1))return false;
        cell->size=uint32_t(data.size());
        std::memcpy(cell->data,data.data(),data.size());
        // A crash in writing/burning remains closed until a new boot.
        return mark(data,"arm") && move(1,2);
    }
    string inspect_base(){
        if(!cell || !move(2,4))return {};
        string data;
        if(cell->size && cell->size<=sizeof cell->data)data.assign(cell->data,cell->size);
        return move(4,2)?data:string{};
    }
    string burn(){
        if(!cell || !move(2,3))return {};
        if(!cell->size || cell->size>sizeof cell->data)return {};
        string data(cell->data,cell->size);
        if(!mark(data,"spent"))return {};
        std::memset(cell->data,0,sizeof cell->data);cell->size=0;
        return move(3,0)?data:string{};
    }
};
