// SPDX-License-Identifier: MIT
#include "pool.hpp"
#include <cassert>
#include <random>
#include <vector>
using namespace pool23;
static View probe(const std::vector<int>&cells,unsigned budget=512){
    return sample(int64_t(cells.size()*unit),[&](int64_t lo,int64_t hi,int64_t*at,size_t*n){
        size_t run=0;
        for(size_t j=lo/unit;j<size_t(hi)/unit;++j){
            run=cells[j]?run+unit:0;
            if(run>*n){*n=run;*at=(j+1)*unit-run;}
        }
        return 0;
    },budget);
}
int main(){
    const std::vector<int> fragmented={1,0,1,1,0,1,0,1,1,1,0,1,0,1};
    auto v=probe(fragmented);
    assert(v.complete && v.free==9*unit && v.largest==3*unit && v.ranges==6);
    assert(v.fraction()>0.64f && v.fraction()<0.65f);
    publish(v);assert(read().free==v.free);
    auto partial=probe(fragmented,2);
    assert(partial.valid && !partial.complete && partial.free<v.free);
    assert(partial.label().find("оценка")!=std::string::npos);
    auto empty=probe({0,0}), full=probe({1,1});
    assert(empty.complete && !empty.free && full.complete && full.fraction()==1.f);
    auto err=sample(unit,[](auto,auto,auto,auto){return -10;});
    assert(!err.valid && !err.complete);
    auto bad=sample(unit,[](auto,auto,int64_t*p,size_t*n){*p=0;*n=unit*2;return 0;});
    assert(!bad.complete && !bad.free);
    int i=0;
    auto changing=sample(2*unit,[&](auto lo,auto hi,int64_t*p,size_t*n){
        *p=lo;*n=i++==0?size_t(hi-lo):0;return 0;});
    assert(!changing.complete && changing.error==-4);
    auto dup=sample(4*unit,[](auto,auto,int64_t*p,size_t*n){*p=unit;*n=unit;return 0;});
    assert(!dup.complete && dup.free==unit);
    Peak peak;
    assert(peak.observe(v,{0,24*MiB,36*MiB}));
    assert(!peak.observe(partial,{}) && peak.used==5*unit && peak.incomplete==1);
    assert(peak.layout.sync==24*MiB && peak.layout.prefetch==36*MiB);
    assert(!peak.can_fit(partial,unit,unit,unit,unit));
    assert(peak.can_fit(v,2*unit,2*unit,unit,2*unit));
    assert(!peak.can_fit(v,3*unit,2*unit,unit,3*unit));
    assert(!peak.can_fit(v,4*unit,unit,0,4*unit));
    assert(!peak.can_fit(v,unit,unit,9*unit,unit));
    std::mt19937 rng(42);
    for(int j=0;j<4096;j++){
        std::vector<int> a(1+rng()%510);
        Bytes n=0,largest=0,run=0;
        for(auto &x:a){x=rng()&1;n+=x;run=x?run+1:0;largest=std::max(run,largest);}
        auto s=probe(a);
        assert(s.complete && s.free==n*unit && s.largest==largest*unit);
    }
}
