    // Slots belong to this IQ group only. The cache already pins every selected
    // key during plan(), and the next readback synchronizes the previous graph.
    struct Slot236 {
        uint64_t generation=0;
        int key=-1;
        bool pending=false,loan=false;
        uint8_t projection=0;
    };
    std::vector<Slot236> state236;
    std::vector<unsigned> resident236, calls236, heat236, horizon236;
    std::vector<uint64_t> delays236;
    std::vector<double> pressure236;
    uint64_t epoch236=0;
    int members236=0;
    size_t bytes236=0;
    int phase236=-1;
    int loans236=0;
    std::vector<std::pair<int,uint64_t>> inflight236;
    void init236(int layers,int members,size_t bytes){
        members236=members;bytes236=bytes;
        state236.resize(n_slots);
        resident236.resize(layers);calls236.resize(layers);
        pressure236.resize(layers);delays236.resize(layers);
        heat236.resize(crf.size());horizon236.resize(crf.size());
    }
    void phase_change236(int il,int64_t n){
        const auto epoch=block236::active;
        int phase=ps5lm22::index();
        if(phase236!=phase || epoch236!=epoch){
            if(epoch236!=epoch || (phase==1 && phase236!=1 && phase236>=0)){
                if(block236::opt().policy() || block236::opt().trace){
                std::fill(heat236.begin(),heat236.end(),0);
                std::fill(horizon236.begin(),horizon236.end(),0);
                std::fill(pressure236.begin(),pressure236.end(),0);
                std::fill(calls236.begin(),calls236.end(),0);
                std::fill(delays236.begin(),delays236.end(),0);
                }
            }
            if(loans236){
                for(auto &x:state236)x.loan=false;
                block236::stats().returned+=loans236;loans236=0;
            }
            phase236=phase;epoch236=epoch;
        }
        if(phase==2||phase==3)calls236[il]+=unsigned(n);
    }
    int priority236(int key)const{
        if(key<0)return 0;
        const int l=key_layer(key);
        const auto &o=block236::opt();
        if(o.tail32||o.tail128)return block236::accepted<unsigned(o.tail32?32:128)&&horizon236[key]>0;
        if(o.forecast)return horizon236[key]>calls236[l] && phase236!=1;
        if(o.profile)return block236::history.score(phase236,key);
        if(o.admit||o.loan)return heat236[key]>=2;
        return 0;
    }
    // Soft constraints. Scan only a bounded number of alternatives and never
    // steal any expert selected by this batch, even under full pressure.
    int select236(int il,bool prefill){
        const int original=victim(il);
        const auto &o=block236::opt();
        if(!o.policy() || key_of[original]<0)return original;
        const int capacity=std::max(0,n_slots-loans236);
        const double share=double(capacity)/std::max(1,members236);
        double mass=0;
        if(o.miss||o.cost)for(double d:pressure236)mass+=d;
        auto rank=[&](int s){
            const int k=key_of[s],l=key_layer(k);
            if(o.loan && prefill && state236[s].loan && heat236[k]<2)return -3;
            if(priority236(k))return 2;
            if(o.equal||o.miss||o.cost){
                double quota=mass>0?share*.5+capacity*.5*pressure236[l]/mass:share;
                if(resident236[l]>quota)return -1;
            }
            if(o.admit && transient[s])return -1;
            return 0;
        };
        int best=original,score=rank(best);
        if(score==2)++block236::stats().protectedN;
        if(score<=0&&!o.equal&&!o.miss&&!o.cost&&!o.loan)return best;
        int left=24;
        for(int c=0;c<n_class&&left>0;++c){
            for(int s=head[c];s>=0&&left>0;s=next[s],--left){
                if(is_selected(il,key_of[s])||state236[s].pending)continue;
                if(key_of[s]<0)return s;
                int q=rank(s);
                if(q<score){best=s;score=q;if(q<0) return best;}
            }
        }
        return best;
    }
    void assign236(int s,int key,bool prefill){
        auto &x=state236[s];
        GGML_ASSERT(!x.pending);
        if(x.key>=0)--resident236[key_layer(x.key)];
        ++resident236[key_layer(key)];
        if(x.loan){x.loan=false;--loans236;++block236::stats().returned;}
        if(block236::opt().loan && prefill && phase236==1 && loans236<std::min(n_slots/8,std::max(0,n_slots-n_expert))
           && heat236[key]<2){
            x.loan=true;++loans236;++block236::stats().loaned;
        }
        x.key=key;++x.generation;x.projection=0;x.pending=true;
        inflight236.emplace_back(s,x.generation);
    }
    void publish236(int il,uint64_t wait,size_t projections){
        const auto tag=block236::active;
        const bool current=epoch236==tag && ps5lm23::owns(tag);
        const unsigned mask=(1u<<std::min<size_t>(7,projections))-1;
        for(auto op:inflight236){
            auto &x=state236[op.first];
            GGML_ASSERT(x.generation==op.second && key_of[op.first]==x.key && x.pending);
            x.projection=uint8_t(mask);x.pending=false;
        }
        inflight236.clear();
        if(!current)return;
        delays236[il]=wait;
        auto &m=block236::stats();m.exposure+=wait;
        if(block236::opt().profile && n_expert==256 && il<64 && ps5lm23::current){
            for(int e:uniq){
                bool missed=std::binary_search(misses.begin(),misses.end(),e);
                block236::history.note(phase236,make_key(il,e),missed,misses.empty()?0:wait/misses.size());
            }
        }
    }
