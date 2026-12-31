"""Emit standalone checks for the installed 0139 header, without model files."""
from pathlib import Path
import sys

include = Path(sys.argv[1])
block = (include / "ps5lm-block236.h").read_text()
start = block.index("auto dump=[]", block.index("void trace(int il,"))
end = block.index("dump(miss);", start)
program = r'''
#include "ps5lm-expert244.hpp"
#include "ps5lm-lora1.hpp"
#include "context244.hpp"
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
        assert(split.layer==7 && split.start==10 && split.last==40);
        assert(split.earliest==20 && split.latest==25);
        assert(split.partial_measured==1 && split.partial_hi==20);
        open();submit();tick=30;fence=0;t.copied(1024);t.finish(7,1,true);
        assert(split.covered==1 && split.measured==2 && split.lo==15 && split.hi==20);
        assert(split.peak==20 && split.last==40 && split.latest==25);
        open();tick=25;t.copied(1024);t.finish(7,1,true);
        assert(split.unknown==1 && split.measured==2);
        open();submit();tick=30;t.copied(512);t.finish(7,1,true);
        assert(split.failed==1);
        open();submit();tick=30;t.copied(1024);t.finish(7,2,true);
        assert(split.layers==4);
        t.start(2,8,1,false,&fence,8,0,512);
        tick=50;t.demand(8);tick=80;t.copied(4096);t.finish(8,2,true);
        assert(t.by[1][0].lo==30 && t.by[1][0].hi==30);
        assert(t.by[1][0].layer==8 && t.by[1][0].start==50 && t.by[1][0].last==80);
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
struct Tensor { int ne[4]; uint64_t nb[3]; unsigned type; };
void check_controls(){
    std::string mix="000";
    for(int pct=0;pct<=200;pct+=25){
        const int n=ltrial::get(mix,0);
        assert(n==pct);
        assert(ltrial::lora_step(n,1,25,false)==std::min(200,n+25));
        assert(ltrial::lora_step(n,-1,25,false)==std::max(0,n-25));
        ltrial::set(mix,0,ltrial::lora_step(n,0,25,true));
    }
    assert(ltrial::get(mix,0)==0);
    assert(ltrial::lora_step(37,-1,25,false)==25);
    assert(ltrial::lora_step(37,1,25,false)==50);
    assert(ltrial::lora_step(37,0,1,true)==50);
    assert(ltrial::lora_step(37,1,5,false)==40);
    assert(ltrial::lora_step(37,-1,1,false)==36);
    using context244::usage;
    for(const auto *bad:{"","{}","[]","[null]","[{}]",R"([{"n_ctx":0,"n_prompt_tokens":4}])",
                         R"([{"n_ctx":50,"n_prompt_tokens":-1}])"})assert(usage(bad)=="—");
    assert(usage(R"([{"n_ctx":131072,"n_prompt_tokens":0}])")=="0%");
    assert(usage(R"([{"n_ctx":131072,"n_prompt_tokens":13}])")=="<1%");
    assert(usage(R"([{"n_ctx":131072,"n_prompt_tokens":65536,"n_decoded":8000}])")=="50%");
    assert(usage(R"([{"n_ctx":128,"n_prompt_tokens":130}])")=="100%");
    assert(usage(R"([{"n_ctx":100,"n_prompt_tokens":99},
                     {"n_ctx":200,"n_prompt_tokens":80,"is_processing":true},
                     {"n_ctx":400,"n_prompt_tokens":100,"is_processing":true}])")=="40%");
}
int main(){
    check_controls();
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
    // Canonical first-shard offsets from the pinned IQ4_XS directory.
    constexpr uint64_t down[40]={
        799609504ULL,1275782560ULL,1794062496ULL,2281903008ULL,2751514528ULL,
        3227687584ULL,3703860640ULL,4191701152ULL,4661312672ULL,5137485728ULL,
        5613658784ULL,6101499296ULL,6571110816ULL,7047283872ULL,7523456928ULL,
        8011297440ULL,8480908960ULL,8957082016ULL,9433255072ULL,9921095584ULL,
        10390707104ULL,10866880160ULL,11343053216ULL,11830893728ULL,12300505248ULL,
        12776678304ULL,13252851360ULL,13740691872ULL,14210303392ULL,14686476448ULL,
        15162649504ULL,15650490016ULL,16120101536ULL,16596274592ULL,17072447648ULL,
        17560288160ULL,18029899680ULL,18506072736ULL,18982245792ULL,19470086304ULL,
    };
    constexpr uint64_t delta[3]={152109056,297934848,0};
    // Physical SHA is not the logical SHA stored in the packed header.
    constexpr auto full01=[](std::string_view source){
        return xl_profile(16161598976ULL,source,
            "671f7ac882ef39529cfe44c0e6d766b2b1573ce4edaa5caed2920c6be9e75be2",
            "2769eb306ec68649a04acc90ed23395138715c1bf36727c37693c1f87ee33a51");
    };
    static_assert(full01("f58a5a1d846be44e82adda3b341237e99f04957be185304ac89cc7358e52055c")==&q2_full01);
    static_assert(!full01("30fe4495bae1ccd057f68736d90ad2e2319df5bff96b0ea3ac4a8ddec17fea14"));
    static_assert(!full01("ba1ed0ef5fb65487e798b3cda07960e525329a6de4f99370507962f0cf124e70"));
    // Full-01 uses the base offsets, never those of the December donor.
    for(const auto &layout:{q2_base,q2_swift,q2_full01}){
        const bool base=layout.profile!=Profile244::swift_q2_legacy;
        const uint64_t a=13488030816ULL,b=15310680032ULL;
        for(auto &bits:mapped)bits.store(0);
        main244.layout=layout;
        main244.data=data_start;
        main244.original[39][2]=base?a:b;
        attached.store(true);
        apr_ready.store(true);
        Source src{0,base?b:a,0};
        Tensor t{{512,2048,256,1},{0,0,557056},23};
        bool rejected=false;
        try { map(39,2,src,&t); }
        catch(const std::runtime_error &) { rejected=true; }
        assert(rejected && !src.step244 && !mapped[39].load());
        src.offs=main244.original[39][2];
        map(39,2,src,&t);
        assert(src.offs==12934520832ULL && src.step244==1359872ULL &&
               src.offs+255*src.step244+t.nb[2]==13281845248ULL && !ready());
    }
    for(const auto &layout:{iq2_s,iq4_xs}){
        for(auto &bits:mapped)bits.store(0);
        main244.layout=layout;
        main244.data=layout.iq4()?11067392ULL:8u*1024u*1024u;
        attached.store(true);
        apr_ready.store(true);
        assert(!ready());
        uint64_t position=main244.data;
        for(unsigned layer=0;layer<40;++layer){
            Source src[3]{};
            for(unsigned p=0;p<3;++p){
                Tensor t{{p==2?512:2048,p==2?2048:512,256,1},{0,0,layout.width(layer,p)},layout.kind(layer,p)};
                // IQ4 offsets come from its authenticated GGUF, not the IQ2 table.
                main244.original[layer][p]=layout.iq4()?down[layer]+delta[p]:iq2_offsets[layer][p];
                src[p].offs=main244.original[layer][p];
                Source shifted=src[p];
                shifted.offs+=32;
                bool bad_offset=false;
                try { map(layer,p,shifted,&t); }
                catch(const std::runtime_error &) { bad_offset=true; }
                assert(bad_offset && !shifted.step244);
                Tensor wrong=t;
                wrong.nb[2]=(layout.iq4()?iq2_s:iq4_xs).width(layer,p);
                bool mismatch=false;
                try { map(layer,p,src[p],&wrong); }
                catch(const std::runtime_error &) { mismatch=true; }
                assert(mismatch && !src[p].step244);
                map(layer,p,src[p],&t);
                assert(src[p].file==0);
                bool rejected=false;
                try { map(layer,p,src[p],&t); }
                catch(const std::runtime_error &) { rejected=true; }
                assert(rejected);
            }
            for(unsigned e=0;e<256;++e)for(unsigned p=0;p<3;++p){
                assert(src[p].offs+e*src[p].step244==position);
                position+=1024*(layout.iq4()?(p==2?576:544):
                                p==2?(layer<24?392:440):(layer<32?328:392));
            }
        }
        assert(position==main244.data+(layout.iq4()?17448304640ULL:11458838528ULL) && ready());
        apr_ready.store(false);
        assert(!ready());
    }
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
