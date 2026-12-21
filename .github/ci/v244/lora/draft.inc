// Optional signed extension to the one-shot .L ticket. No arbitrary paths.
// 1 = Agent-Merge IQ4_NL, 2 = dymoo A, 3 = AgentionAI Q4_K_M.
// No Track B (hc_mean) or mixed draft on the attn_mix path.
struct Extra {
    unsigned mode=0,draft=0;
    uint64_t bytes=0;
    std::string sha;
    bool operator==(const Extra& other)const{
        return mode==other.mode&&draft==other.draft&&bytes==other.bytes&&sha==other.sha;
    }
    std::string path()const{
        return "/data/PS5LM/drafts244/d"+std::to_string(draft)+"-"+sha.substr(0,32)+".gguf";
    }
};
inline Extra extra;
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
    int expected()const{
        if(!trial.test)return 0;
        const auto *q=trial.test->quarters;
        return int(bool(q[0]))+250*int(bool(q[1]))+2*int(bool(q[2]));
    }
};
inline Coverage coverage;
