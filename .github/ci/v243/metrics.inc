#if defined(__PROSPERO__)
// Driver-wide snapshots since process start, including warm-up and prefill.
// The driver never prints from the submission path.
extern "C" void ps5lm_fw700_read(unsigned long long *out);
#endif

// Amounts below are logical graph writes. No bandwidth or GPU time is inferred.
struct Boundary24 {
    U kept, rejected;
    Boundary24(U proposed,U output):kept(output-1),rejected(proposed-kept){}
};
struct Verify24 {
    struct Width {
        U rounds=0, kept=0, rejected=0, full=0, verify=0, writes=0, tail=0;
    } by[9]{};
    U invalid=0, verify_clock=0, prev_verify=0, prev_writes=0, draft=0, process=0;
    U device=0, host=0, device_rows=0, host_rows=0, device_us=0, host_us=0, errors=0;
    U common[8]{}, matched[8]{}, adjacent[8]{};
    void inject(bool dev,U rows,U dt,bool ok){
        if(!ok){++errors;return;}
        ++(dev?device:host);
        (dev?device_rows:host_rows)+=rows;
        (dev?device_us:host_us)+=dt;
    }
    void accept(U offered,U output,U dropped,U verify,U writes){
        // output includes the next sample. The committed inputs are the anchor
        // plus the accepted proposals. Do not copy the final sample into KV.
        if(!offered||offered>8||!output||output>offered+1||output+dropped!=offered+1||
           verify<prev_verify||writes<prev_writes){++invalid;return;}
        auto &v=by[offered];
        ++v.rounds;v.kept+=output;v.rejected+=dropped;v.full+=!dropped;
        v.verify+=verify-prev_verify;
        v.writes+=writes-prev_writes;
        prev_verify=verify;prev_writes=writes;
    }
    void state(U rows,U writes,U bytes){
        if(rows>=2&&rows<=9&&writes<=rows){
            // Bucket by actual graph width, separately from acceptance.
            by[rows-1].tail+=writes>1?(writes-1)*bytes:0;
        }
    }
    void report(int task)const{
        using ps5lm13::log;
#if defined(__PROSPERO__)
        unsigned long long totals[6]{};
        ps5lm_fw700_read(totals);
        log("fw700 task=%d mode=direct scope=process calls=%llu submit_us=%llu suspend_us=%llu suspend_ge8ms=%llu errors=%llu last_rc=0x%08x",
            task,totals[0],totals[1],totals[2],totals[3],totals[4],static_cast<unsigned>(totals[5]));
#endif
        for(int i=1;i<=8;++i){
            const auto &v=by[i];
            if(v.rounds||v.tail)
                log("commit24 task=%d depth=%d rounds=%llu committed=%llu dropped=%llu full=%llu verify_us=%llu state_interval_B=%llu graph_extra_B=%llu invalid=%llu",
                    task,i,v.rounds,v.kept,v.rejected,v.full,v.verify,v.writes,v.tail,invalid);
        }
        log("features24 task=%d draft_us=%llu process_us=%llu device_calls=%llu device_rows=%llu device_us=%llu host_calls=%llu host_rows=%llu host_us=%llu error=%llu invalid=%llu",
            task,draft,process,device,device_rows,device_us,host,host_rows,host_us,errors,invalid);
    }
};
