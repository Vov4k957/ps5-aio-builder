// SPDX-License-Identifier: MIT
#include "ps5lm-v22.h"
#ifndef CONTROL22
#include "ps5lm-v23.h"
#endif
#include <cassert>
#include <fstream>
#include <sstream>
#include <thread>
int main(int argc,char**argv){
    namespace q=ps5lm22;
    assert(argc==2 && q::detail());
    q::fingerprint=42;
    auto fill=[](unsigned n){
        q::phase=1;q::role=1;
        auto &l=q::layers[1][3];
        l.calls+=n;l.freq[2]+=n;l.routes+=n;l.hit+=n;
        q::route[3].n=3;
    };
#ifdef CONTROL22
    fill(3);
    // Exact v22 skipped drain on aborted13.
    fill(2);q::drain(2);
    fill(1);q::drain(3);
#else
    namespace t=ps5lm23;
    static_assert(sizeof(t::Request)<12288);
    t::begin(1,true);fill(3);auto old=t::epoch();
    q::layers[2][2].plan=7;
    t::end(1,true);
    assert(!q::layers[1][3].calls && !q::route[3].n && !q::layers[2][2].plan);
    t::begin(2,true);
    q::row("R\t2\t1\t98304\t0\t128\t1\t0\t0\t0\t12\t0\t0\t42\t0\t9\n");
    {
        t::Phase p(1,128);fill(2);
        auto current=t::epoch();
        t::ready(old,3,4,5);
        t::end(1,true);
        assert(t::owns(current) && q::route[3].n==3 && q::layers[1][3].calls==2);
        std::thread late([=]{t::ready(old,3,4,5);assert(!t::owns(old));});late.join();
        assert(!t::current->ranges);
        t::ready(current,2,1024,129);
        assert(t::current->ranges==2);t::dispatch();
        t::plan(1,0);t::plan(1,0);
        p.finish(true);
    }
    t::end(2,false);
    t::begin(3,true);q::row("R\t3\t1\t98304\t0\t128\t1\t0\t0\t0\t12\t0\t0\t42\t0\t9\n");fill(1);t::end(3,false);
    t::begin(4,true);fill(11);t::end(4,true);
    t::begin(5,false);fill(12);t::end(5,false);
    t::begin(6,true);fill(20);
    {t::Phase p(3,3);}
    t::end(6,false);
    t::begin(7,true);fill(33);++q::dropped;t::end(7,false);
    t::begin(8,true);fill(4);t::begin(9,true);
    assert(!q::layers[1][3].calls && !q::route[3].n);
    t::end(9,true);
    for(auto n:{0,1,2,8,9,31,32,64,65,256})assert(t::bucket(n)==(n==0?0:n<=8?1:n<=31?2:n<=64?3:4));
#endif
    std::ifstream f(argv[1]);assert(f.good());
    std::string line;int i=0,z=0;
    while(std::getline(f,line)){
        if(line.substr(0,2)=="Z\t")++z;
        if(line.substr(0,2)!="L\t")continue;
        std::istringstream s(line);char c;int id,p,l,g,n;
        assert(s>>c>>id>>p>>l>>g>>n);assert(id==i+2);
#ifdef CONTROL22
        assert(n==(i?1:5));
#else
        assert(n==(i?1:2));
#endif
        ++i;
    }
    assert(i==2);
#ifndef CONTROL22
    assert(z==2);
#endif
}
