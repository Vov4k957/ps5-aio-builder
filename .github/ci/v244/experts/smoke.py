"""Emit standalone checks for the installed 0139 header, without model files."""
from pathlib import Path
import sys

include = Path(sys.argv[1])
block = (include / "ps5lm-block236.h").read_text()
start = block.index("auto dump=[]", block.index("void trace(int il,"))
end = block.index("dump(miss);", start)
program = r'''
#include "ps5lm-expert244.hpp"
#include <cassert>
#include <cstring>
#include <vector>

namespace ps5lm13 {
    using U=unsigned long long;
    U tick=0;
    U us(){return tick;}
    void log(const char *,...){}
}
namespace b2310 {
    using ps5lm13::U;
    using ps5lm13::us;
    @TAIL@
    void check_tail(){
        using ps5lm13::tick;
        Tail244 t;
        int fence=0;
        auto open=[&](){
            t.start(1,7,3,true,&fence,8,7,1024);
            tick=10;t.demand(7);
            t.graph(&fence,&fence);
        };
        auto submit=[&](){
            tick=15;
            t.submit(&fence,+[](void *p){return *static_cast<int *>(p);});
        };
        auto &split=t.by[3][1];
        open();submit();tick=20;t.sample();tick=25;fence=1;t.sample();
        tick=35;t.copied(512);tick=40;t.copied(512);t.finish(7,1,true);
        assert(split.measured==1 && split.lo==15 && split.hi==20 && split.ready_B==7168);
        assert(split.partial_measured==1 && split.partial_hi==20);
        open();submit();tick=30;fence=0;t.copied(1024);t.finish(7,1,true);
        assert(split.covered==1 && split.measured==2 && split.lo==15 && split.hi==20);
        open();tick=25;t.copied(1024);t.finish(7,1,true);
        assert(split.unknown==1 && split.measured==2);
        open();submit();tick=30;t.copied(512);t.finish(7,1,true);
        assert(split.failed==1);
        open();submit();tick=30;t.copied(1024);t.finish(7,2,true);
        assert(split.layers==4);
        t.start(2,8,1,false,&fence,8,0,512);
        tick=50;t.demand(8);tick=80;t.copied(4096);t.finish(8,2,true);
        assert(t.by[1][0].lo==30 && t.by[1][0].hi==30);
        t.start(2,8,1,false,&fence,8,8,512);t.finish(8,2,true);
        assert(t.by[1][0].hot==1 && t.by[1][0].measured==1);
    }
}

namespace ps5lm22 {
    std::string text;
    unsigned dropped=0;
    bool fail=false;
    void row(const char *fmt,const char *s){
        assert(!std::strcmp(fmt,"%s"));
        if(fail || !*s)++dropped;
        else text+=s;
    }
}

struct Source { unsigned file; uint64_t offs,step244; };
struct Tensor { int ne[4]; uint64_t nb[3]; };
int main(){
    b2310::check_tail();
    @DUMP@
    for(int n:{0,1,255,256,257,2048,4096}){
        std::vector<int32_t> v(n,175);
        ps5lm22::text.clear();
        dump(v);
        assert(!ps5lm22::dropped && ps5lm22::text.size()==2u*n);
        for(int i=0;i<n;++i)assert(ps5lm22::text.compare(i*2,2,"af")==0);
    }
    ps5lm22::fail=true;
    dump(std::vector<int32_t>(256,1));
    assert(ps5lm22::dropped==1);
    using namespace expert244;
    integrated=true;
    main244.data=8u*1024u*1024u;
    attached.store(true);
    apr_ready.store(true);
    assert(!ready());
    uint64_t position=main244.data;
    for(unsigned layer=0;layer<40;++layer){
        Source src[3]{};
        for(unsigned p=0;p<3;++p){
            Tensor t{{p==2?512:2048,p==2?2048:512,256,1},{0,0,width(layer,p)}};
            src[p].offs=original[layer][p];
            map(layer,p,src[p],&t);
            assert(src[p].file==0);
            bool rejected=false;
            try { map(layer,p,src[p],&t); }
            catch(const std::runtime_error &) { rejected=true; }
            assert(rejected);
        }
        for(unsigned e=0;e<256;++e)for(unsigned p=0;p<3;++p){
            assert(src[p].offs+e*src[p].step244==position);
            position+=1024*(p==2?(layer<24?392:440):(layer<32?328:392));
        }
    }
    assert(position==main244.data+11458838528ULL && ready());
    apr_ready.store(false);
    assert(!ready());
}
'''
with Path("smoke.cpp").open("x") as f:
    installed = (include / "ps5lm-block2.h").read_text()
    tail = Path(__file__).with_name("tail.inc").read_text()
    if installed.count(tail) != 1:
        raise ValueError("unexpected readiness instrumentation")
    f.write(program.replace("@DUMP@", block[start:end]).replace("@TAIL@", tail))

# Reuse the production duplicate map in the Swift PLE host checks.
start_rows = block.index("struct Rows {")
end_rows = block.index("\n};", start_rows) + 3
Path("ple-scatter.inc").write_text(block[start_rows:end_rows] + "\n")
