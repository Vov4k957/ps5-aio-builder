// SPDX-License-Identifier: GPL-3.0-or-later
#include "screen_final.hpp"
#include <cassert>
#include <cstdio>
using namespace pool23;
int main(){
    for(int mask=0;mask<4096;mask++){
        auto query=[=](int64_t a,int64_t b,int64_t*at,size_t*n){
            int best=0,begin=-1,run=0;
            for(int i=int(a/unit);i<int(b/unit);i++){
                run=(mask>>i&1)?run+1:0;
                if(run>best){best=run;begin=i-run+1;}
            }
            *at=-5;*n=SIZE_MAX;
            if(!best)return int(0x8002000cu);
            *at=begin*unit;*n=best*unit;return 0;
        };
        auto m=sample(unit*12,query);
        assert(m.complete && m.valid && m.free==__builtin_popcount(mask)*unit);
        int largest=0;
        for(int v=mask;v;v&=v<<1)++largest;
        assert(m.largest==largest*unit);
        if(mask==5)assert(!sample(unit*12,query,1).complete);
    }
    int n=0;
    auto change=[&](int64_t,int64_t,int64_t *at,size_t*l){
        *at=0;*l=unit;return ++n==1?0:int(0x8002000cu);};
    assert(sample(unit,change).error==-4);
    auto invalid=sample(unit,[](auto,auto,auto,auto){return -7;});
    assert(!invalid.complete && invalid.label()=="Свободно —");
    assert(!sample(unit,[](auto,auto,auto a,auto b){*a=1;*b=unit;return 0;}).complete);
    using namespace screen_final;
    Gesture g;
    assert(g.step(0,true,true,false)==Event::none);
    assert(g.step(100000,true,false,false)==Event::memory);
    for(int i=0;i<=50;i++)
        assert(g.step(200000+i*100000,true,true,false)==(i==50?Event::open:Event::none));
    assert(g.consume && g.step(5300000,true,true,true)==Event::none);
    assert(g.step(5400000,true,false,true)==Event::none && !g.consume);
    g.step(5500000,true,true,false);g.step(5600000,false,true,false);
    assert(g.step(5700000,true,false,false)==Event::none);
    g.step(5800000,true,true,false);g.gap(6400000);
    assert(g.step(6500000,true,false,false)==Event::none);
    Alerts a;View v{};v.total=100*MiB;v.free=10*MiB;
    assert(!a.observe(v,0));v.complete=v.valid=true;
    assert(a.observe(v,1) && !a.observe(v,2));
    v.free++;for(int k=1;k<=3;k++)assert(!a.observe(v,k*1000000));
    --v.free;assert(a.observe(v,4000000));
    Peak peak;assert(!peak.observe(invalid,{}));assert(peak.observe(v,{}));
    assert(peak.used==90*MiB && peak.accepted==1 && peak.incomplete==1);
    puts("pool 4096, gestures, recovery and warning latch OK");
}
