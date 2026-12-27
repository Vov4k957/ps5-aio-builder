// Single-slot, same-epoch counters only. No token ids and no per-row logging.
struct Obs244 {
    bool on=false;
    Tail244 tail;
    // At most one measured interval per operation and phase. All timestamps
    // come from ps5lm13::us(), never from a GPU clock or a log flush.
    enum Op { host, sync_host, apr_wait, pf_wait, copier, fallback, checkpoint, system_load, ops };
    struct Peak { U start=0,end=0,n=0; };
    Peak spans[5][ops]{};
    static_assert(sizeof(spans)<=1024, "review timeline storage budget");
    U entered=0;
    void span(Op op,U start,U end){
        if(!on || !entered || start<entered || end<start)return;
        auto &v=spans[ps5lm22::index()][op];
        if(!v.n || end-start>v.end-v.start){v.start=start;v.end=end;}
        ++v.n;
    }
    void timeline(int task)const{
        if(!entered)return;
        static constexpr const char *names[]={
            "host","sync","apr","prefetch","copy","fallback","checkpoint","system"
        };
        static_assert(sizeof(names)/sizeof(*names)==ops,"timeline operation mismatch");
        unsigned rows=0;
        for(unsigned p=0;p<5;++p)for(unsigned k=0;k<ops;++k){
            const auto &v=spans[p][k];
            if(!v.n)continue;
            ps5lm13::log("span244 task=%d phase=%u op=%s count=%llu start_us=%llu end_us=%llu",
                task,p,names[k],v.n,v.start,v.end);
            ++rows;
        }
        ps5lm13::log("timeline244 task=%d epoch=%llu entered_us=%llu spans=%u",
            task,ps5lm23::epoch(),entered,rows);
    }
    U ffn_total=0,ffn_begin=0,ffn_both=0,ffn_shared=0,ffn_prefill=0;
    ple244::Counts ple[5]{};
    struct IO244 {
        U waves=0,ranges=0,commands=0,bytes=0,prefetch=0,pf_commands=0;
        U requests=0,hits=0,fallback=0,wait=0,pf_wait=0,copy=0;
    } io[5][3]{};
    IO244 &io244(int p,unsigned file,size_t size){
        // Swift submits separate batches for routed matrices, PLE and token rows.
        const bool expert=size==335872 || size==401408 || size==450560 ||
                          size==544*1024 || size==576*1024;
        const unsigned kind=file==1?1:expert?0:2;
        return io[p>=1&&p<=4?p:0][kind];
    }
    U waitBytes=0,readyBytes=0,busy=0,skip=0,issued=0,bankPeak=0,banks=0,failed=0,released=0;
    U sync=0,syncs=0,target=0,decode=0,replay=0,verify=0,peak=0;
    U seen[9]{},kept[9]{},cost[9]{},predicted[9]{},predN[9]{},actual[9]{};
    struct Shape {U count=0,rows=0,logits=0,us=0,fail=0,low=0,high=0;};
    Shape shape[2][12]{};
    struct MoE {
        U calls=0,need=0,miss=0,bytes=0,wait=0,evict=0,peak=0;
        U hints=0,hits=0,late=0,published=0,gen=0,invalid=0;
    } phase[5]{};
    MoE& group(int p){return phase[p>=1&&p<=3?p:0];}
    void micro(bool draft,U rows,U logits,U dt,bool ok){
        constexpr U end[]={1,8,9,63,64,65,128,255,256,257,512};
        unsigned k=0;
        while(k<11&&rows>end[k])++k;
        auto &s=shape[int(draft)][k];
        ++s.count;s.rows+=rows;s.logits+=logits;s.us+=dt;s.fail+=!ok;
        if(!s.low||s.low>rows)s.low=rows;
        if(s.high<rows)s.high=rows;
        if(!draft&&rows>peak)peak=rows;
    }
    // Prequential shadow estimate only. No probability is obtained from future
    // accepts. Never treat a censored (unverified) suffix as a rejection.
    void round(U d,U emitted,U dt){
        if(!d||d>8||!emitted||emitted>d+1)return;
        U product=1000000,expect=product;
        bool mature=true;
        for(U i=1;i<=d;++i){
            if(seen[i]<8){mature=false;break;}
            product=product*kept[i]/seen[i];expect+=product;
        }
        if(mature){++predN[d];predicted[d]+=expect;actual[d]+=emitted;}
        cost[d]+=dt;
        for(U i=1;i<=d&&i<=emitted;++i){++seen[i];kept[i]+=i<emitted;}
    }
    void report(int task)const{
        if(!on)return;
        timeline(task);
        tail.report(task);
        using ps5lm13::log;
        if(ffn_total)log("ffn244 task=%d rows=256 layers=%llu begin=%llu shared=%llu both=%llu prefill=%llu",
            task,ffn_total,ffn_begin,ffn_shared,ffn_both,ffn_prefill);
        for(unsigned p=0;p<5;++p){
            const auto &c=ple[p];
            if(!c.batches)continue;
            log("ple244 task=%d phase=%u batches=%llu rows=%llu hits=%llu dedup=%llu loads=%llu evicted=%llu reread=%llu untracked=%llu",
                task,p,c.batches,c.rows,c.hits,c.dedup,c.loads,c.evictions,c.reread,c.untracked);
            log("pleio244 task=%d phase=%u pages=%llu revisit=%llu crossing=%llu paired=%llu work_us=%llu finish_us=%llu sample_us=%llu",
                task,p,c.pages,c.revisit,c.crossing,c.paired,c.work_us,c.finish_us,c.sample_us);
        }
        for(unsigned p=0;p<5;++p)for(unsigned k=0;k<3;++k){
            const auto &s=io[p][k];
            if(!s.waves&&!s.prefetch&&!s.requests)continue;
            log("reads244 task=%d phase=%u source=%s waves=%llu ranges=%llu commands=%llu sync_B=%llu pf_B=%llu pf_commands=%llu",
                task,p,k==0?"moe":k==1?"ple":"other",s.waves,s.ranges,s.commands,s.bytes,s.prefetch,s.pf_commands);
            log("traffic244 task=%d phase=%u source=%s requests=%llu hits=%llu fallback=%llu wait_us=%llu pf_wait_us=%llu copy_us=%llu",
                task,p,k==0?"moe":k==1?"ple":"other",s.requests,s.hits,s.fallback,s.wait,s.pf_wait,s.copy);
        }
        log("wall244 task=%d decode_us=%llu verify_us=%llu replay_us=%llu sync_us=%llu syncs=%llu peak_rows=%llu calls=%llu",
            task,decode,verify,replay,sync,syncs,peak,target);
        log("bank244 task=%d busy=%llu skipped=%llu issued_B=%llu ready_B=%llu waiting_B=%llu max_B=%llu taken=%llu released=%llu failed=%llu",
            task,busy,skip,issued,readyBytes,waitBytes,bankPeak,banks,released,failed);
        for(int p=0;p<4;++p){
            const auto &g=phase[p];if(!g.calls&&!g.published)continue;
            log("moe244 task=%d phase=%d calls=%llu demand=%llu miss=%llu demand_B=%llu wait_us=%llu max_us=%llu evicted=%llu forecasts=%llu matched=%llu late=%llu published=%llu generation=%llu invalid=%llu",
                task,p,g.calls,g.need,g.miss,g.bytes,g.wait,g.peak,g.evict,g.hints,g.hits,g.late,g.published,g.gen,g.invalid);
        }
        for(int i=0;i<2;++i)for(int k=0;k<12;++k){
            auto &s=shape[i][k];if(!s.count)continue;
            log("micro244 task=%d draft=%d bucket=%d n=%llu rows=%llu lo=%llu hi=%llu logits=%llu host_us=%llu failed=%llu",
                task,i,k,s.count,s.rows,s.low,s.high,s.logits,s.us,s.fail);
        }
        for(int i=1;i<=8;++i)if(seen[i]||predN[i]||cost[i])
            log("shadow244 task=%d position=%d observed=%llu survived=%llu model_n=%llu predicted_u=%llu actual=%llu verify_us=%llu",
                task,i,seen[i],kept[i],predN[i],predicted[i],actual[i],cost[i]);
    }
};
