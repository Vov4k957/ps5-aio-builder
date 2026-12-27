// Within b2310. Stored in the request's thread-local Obs244, never in the
// driver or a reusable command buffer. The only clock is ps5lm13::us().
struct Tail244 {
    struct Count {
        U layers=0,partial=0,hot=0,need=0,ready=0,need_B=0,ready_B=0;
        U measured=0,unknown=0,failed=0,covered=0,lo=0,hi=0,peak=0,span=0;
        U partial_measured=0,partial_lo=0,partial_hi=0;
        U start=0,last=0,earliest=0,latest=0;
        int layer=-1;
    } by[5][2]{};
    struct Pending {
        int layer=-1,phase=0;
        bool split=false,invalid=false;
        U epoch=0,total=0,hits=0,width=0,start=0,last=0,bytes=0;
        const void *backend=nullptr;
        void *ctx=nullptr;
        int (*query)(void *)=nullptr;
        U earliest=0,latest=0;
    } p;

    void start(U epoch,int layer,int phase,bool split,const void *backend,
               U selected,U hits,U width){
        p={};
        if(!epoch || phase<1 || phase>4 || !selected || hits>selected || !width)return;
        p.layer=layer;p.epoch=epoch;p.phase=phase;p.split=split;p.backend=backend;
        p.total=selected;p.hits=hits;p.width=width;
    }
    void demand(int layer){
        if(p.layer==layer && p.total>p.hits)p.start=us();
    }
    bool watching()const{return p.split && p.start && !p.invalid && !p.last;}
    void graph(const void *backend,void *ctx){
        if(!watching() || backend!=p.backend)return;
        p.ctx=ctx;
        p.query=nullptr;p.earliest=p.latest=0;
    }
    // A later submission supersedes an earlier fence, including one whose
    // fence cannot be observed. Never borrow a transfer or almost-ready fence.
    void submit(void *ctx,int (*probe)(void *)){
        if(!watching() || !ctx || ctx!=p.ctx)return;
        p.query=probe;p.earliest=probe?us():0;p.latest=0;
    }
    void signalled(void *ctx){
        if(watching() && p.query && p.ctx==ctx && !p.latest)p.latest=us();
    }
    void sample(){
        if(!watching() || !p.query || p.latest)return;
        const U before=us();
        const int status=p.query(p.ctx);
        if(status>0)p.latest=us();
        else if(!status)p.earliest=before;
        else p.invalid=true;
    }
    void copied(U bytes){
        if(!p.start || !bytes || p.invalid)return;
        p.bytes+=bytes;
        if(p.bytes>(p.total-p.hits)*p.width){p.invalid=true;return;}
        if(p.bytes==(p.total-p.hits)*p.width){
            const U end=us();
            sample();
            p.last=end;
        }
    }
    void finish(int layer,U epoch,bool valid){
        const auto x=p;p={};
        if(x.layer<0 || !valid || x.layer!=layer || x.epoch!=epoch)return;
        auto &c=by[x.phase][x.split];
        ++c.layers;c.need+=x.total;c.ready+=x.hits;
        c.need_B+=x.total*x.width;c.ready_B+=x.hits*x.width;
        if(x.hits==x.total){++c.hot;return;}
        if(x.hits)++c.partial;
        if(x.invalid || !x.start || !x.last || x.last<x.start ||
           x.bytes!=(x.total-x.hits)*x.width){++c.failed;return;}
        // In the plain path selection already synchronized this backend.
        // On split work bracket fence completion between the last observed
        // pending state and the first signal. Missing evidence is not zero.
        U lo=x.last-x.start,hi=lo;
        if(x.split){
            if(!x.earliest || (!x.latest && x.earliest<x.last) ||
               (x.latest && x.latest<x.earliest)){++c.unknown;return;}
            lo=x.latest && x.latest<x.last?x.last-x.latest:0;
            hi=x.earliest<x.last?x.last-x.earliest:0;
        }
        ++c.measured;c.lo+=lo;c.hi+=hi;c.span+=x.last-x.start;
        if(x.hits){++c.partial_measured;c.partial_lo+=lo;c.partial_hi+=hi;}
        if(!hi)++c.covered;
        // Keep the witness for the largest upper bound, including a fully
        // hidden copy. Never retain a driver pointer beyond this layer.
        if(c.layer<0 || c.peak<hi){
            c.peak=hi;c.layer=x.layer;c.start=x.start;c.last=x.last;
            c.earliest=x.earliest;c.latest=x.latest;
        }
    }
    void report(int task)const{
        for(int phase=1;phase<=4;++phase)for(int split=0;split<2;++split){
            const auto &c=by[phase][split];if(!c.layers)continue;
            if(c.layer>=0)ps5lm13::log("tailspan244 task=%d phase=%d split=%d layer=%d start_us=%llu end_us=%llu earliest_us=%llu latest_us=%llu",
                task,phase,split,c.layer,c.start,c.last,c.earliest,c.latest);
            ps5lm13::log("last244 task=%d phase=%d split=%d layers=%llu partial=%llu hot=%llu need=%llu ready=%llu need_B=%llu ready_B=%llu",
                task,phase,split,c.layers,c.partial,c.hot,c.need,c.ready,c.need_B,c.ready_B);
            ps5lm13::log("gap244 task=%d phase=%d split=%d measured=%llu unknown=%llu failed=%llu covered=%llu lo_us=%llu hi_us=%llu peak_hi_us=%llu span_us=%llu",
                task,phase,split,c.measured,c.unknown,c.failed,c.covered,c.lo,c.hi,c.peak,c.span);
            if(c.partial)ps5lm13::log("partial244 task=%d phase=%d split=%d measured=%llu lo_us=%llu hi_us=%llu",
                task,phase,split,c.partial_measured,c.partial_lo,c.partial_hi);
        }
    }
};
