struct Coverage {
    std::mutex mutex;
    std::set<std::pair<const void *,std::string>> tensors;
    bool invalid=false;
    void note(const void *adapter,const char *name,float scale){
        std::lock_guard<std::mutex> lock(mutex);
        if(!adapter||!name||!*name||!(scale>0)){invalid=true;return;}
        tensors.emplace(adapter,name);
    }
    int count(){
        std::lock_guard<std::mutex> lock(mutex);
        return invalid?-1:int(tensors.size());
    }
    int expected()const{return trial.pairs;}
};
inline Coverage coverage;
// One sample per accepted token. The UI samples only on short X, with no
// periodic logger, no prefill count and no speculative proposals.
struct RecentRate {
    std::mutex lock;
    struct Bucket { uint64_t time=0;unsigned count=0; };
    std::array<Bucket,21> buckets{};
    int task=-1;
    uint64_t first=0;
    void reset(int id){
        std::lock_guard<std::mutex> g(lock);task=id;first=0;buckets={};
    }
    void token(int id,uint64_t now){
        std::lock_guard<std::mutex> g(lock);
        if(task!=id)return;
        if(!first){first=now;return;}
        const auto t=now/100000;
        auto &b=buckets[t%buckets.size()];
        if(b.time!=t)b={t,0};
        ++b.count;
    }
    double rate(int id,uint64_t now){
        std::lock_guard<std::mutex> g(lock);
        if(id!=task||id<0||!first||now<=first)return 0;
        const auto t=now/100000;
        const uint64_t start=std::max<uint64_t>(first,(t>19?t-19:0)*100000);
        unsigned n=0;
        for(const auto &b:buckets)if(b.time<=t&&t-b.time<20)n+=b.count;
        return n*1000000.0/std::max<uint64_t>(250000,now-start);
    }
};
inline RecentRate speed;
