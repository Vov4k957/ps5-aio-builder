    static bool lr244(){static const bool on=ps5lm22::is("PS5LM_CACHE236","lrfu");return on;}
    struct Entry244 {uint64_t tick=0;unsigned heat=0;};
    std::vector<Entry244> recent244;
    std::vector<std::array<int,4>> pred244;
    uint64_t tick244=0;
    // Age in accesses to this cache group. No wall-clock drift between runs.
    unsigned score244(int k)const{
        const auto &x=recent244[k];
        auto age=(tick244-x.tick)/128;
        const auto heat=age>15?0u:(x.heat>>age);
        unsigned penalty=unsigned(std::min<uint64_t>(delays236[key_layer(k)]/100,15));
        return heat?heat+penalty:0;
    }
    void observe244(int il){
        auto &a=b2310::work.obs;
        bool trace=a.on&&b2310::active();
        if(!trace && !lr244())return;
        if(recent244.empty()){
            recent244.resize(crf.size());
            pred244.resize(calls236.size(),std::array<int,4>{-1,-1,-1,-1});
        }
        ++tick244;
        auto &m=a.group(phase236);
        auto &prev=pred244[il];
        if(trace){
            ++m.calls;m.need+=uniq.size();
            // Previous demand is the prediction, *before* the current route
            // is inserted. Top four by decayed frequency, no future labels.
            for(int k:prev)if(k>=0){
                ++m.hints;
                for(int e:uniq)if(k==make_key(il,e)){
                    ++m.hits;
                    if(slot_map[il][e]>=n_slots)++m.late;
                    break;
                }
            }
        }
        prev.fill(-1);
        for(int e:uniq){
            int k=make_key(il,e);
            unsigned score=score244(k);
            recent244[k]={tick244,std::min(65535u,score+32)};
            if(trace)for(auto &candidate:prev){
                if(candidate<0){candidate=k;break;}
                if(score244(k)>score244(candidate))std::swap(candidate,k);
            }
        }
    }
    int select244(int il,int original){
        if(key_of[original]<0||recent244.empty())return original;
        int best=original;
        unsigned score=score244(key_of[original]);
        int budget=24;
        for(int c=0;c<n_class&&budget>0;++c){
            for(int s=head[c];s>=0&&budget>0;s=next[s],--budget){
                if(state236[s].pending)continue;
                int k=key_of[s];
                if(k<0)return s;
                if(is_selected(il,k))continue;
                auto v=score244(k);
                if(v<score){best=s;score=v;}
            }
        }
        return best;
    }
