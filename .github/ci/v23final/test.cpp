// SPDX-License-Identifier: MIT
#include "ps5lm-v23.h"
#include "ps5lm-identity232.hpp"
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <fstream>
#include <random>
#include <filesystem>
#include <numeric>

struct Hash {
    uint64_t v=7;
    void update(const void*p,size_t n){
        auto q=static_cast<const uint8_t*>(p);
        while(n--)v=v*1099511628211ULL^*q++;
    }
    uint64_t checksum(){return v;}
};
void model(std::string root){
    using namespace identity232;
    auto ranges=[](uint64_t a,uint64_t l,uint64_t b,uint64_t n,bool good){
        uint64_t offsets[]={a,b},sizes[]={l,n};bool ok=true;
        try{final23::ple(offsets,sizes,2,128);}catch(const std::runtime_error&){ok=false;}
        assert(good==ok);
    };
    ranges(0,64,64,64,true);ranges(64,64,0,64,true);ranges(0,4,8,3,true);
    ranges(0,4,3,4,false);ranges(0,4,0,4,false);ranges(0,0,3,4,false);
    ranges(0,4,125,4,false);ranges(0,4,UINT64_MAX-1,4,false);
    std::vector<Part> files{{root+"/a",1,0},{root+"/b",2,1},{root+"/c",3,0}};
    for(auto &f:files)std::ofstream(f.path)<<std::string(block+17,'p');
    auto cache=root+"/cache";
    auto check=[&](bool full,int n,int mode=1,bool store=true){
        Hash h;
        auto r=identify(files,cache,mode,full,h);
        assert(r.ok && r.stored==store && r.hashed==unsigned(n) && r.reused==3u-n);
        if(n==0)assert(r.bytes==0);
        return h.checksum();
    };
    auto first=check(false,3);
    assert(first==check(false,0) && first==check(true,3));
    std::ofstream(files[1].path,std::ios::app)<<"more";
    auto next=check(false,1);
    assert(first!=next && next==check(true,3));
    std::ofstream(cache)<<"bad";
    assert(check(false,3)==next && check(false,0)==next);
    assert(check(false,3,2)!=next);
    cache=root+"/missing/cache";assert(check(false,3,1,false)==next);
    Row r{1,0,1,1,1,3,5,0,0};
    assert(reliable(r));r.inode=0;assert(!reliable(r));
    r.inode=1;r.seconds=0;assert(!reliable(r));
    r.seconds=2;r.nanos=1000000000;assert(!reliable(r));
}
void perf(){
    using namespace ps5lm23;
    Bin b;current=&b;
    for(int n:{256,256,8})executed(n);
    assert(b.micro[4]==2 && b.micro[1]==1 && b.tokens[4]+b.tokens[1]==520);
    for(int n:{8,9,31,32,64,65})executed(n);
    assert(b.micro[1]==2 && b.micro[2]==2 && b.micro[3]==2 && b.micro[4]==3);
    current=nullptr;
    final23::Apr a;
    auto tick=[&](unsigned cost){
        for(unsigned i=0;i<128;i++)assert(!a.note(i%64+1,100));
        for(unsigned i=1;i<=64;i++)assert(a.note(i,cost)==(i==64));
    };
    for(unsigned i=0;i<4;++i){tick(180);assert(a.level==4-i);tick(180);assert(a.level==3-i);}
    tick(60);tick(60);assert(!a.level);tick(60);assert(a.level==1);
    for(int k=0;k<4;k++)tick(100);
    assert(a.level==1 && a.p95on==100);
    assert(final23::value(10,0,0,2<<20)<final23::value(9,0,0,1<<20));
    assert(final23::value(10,0,0)>final23::value(9,0,0));
    assert(final23::value(10,1,0)>final23::value(10,0,60000000));
}
struct Checkpoint{
    int64_t n_tokens; bool pinned=false;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11=std::make_shared<ps5lm_ssd::Ticket>();
};
void replay(){
    policy232::prices.reset(1);
    for(int k=0;k<3;k++)policy232::prices.note(policy232::prefill,100,125);
    for(auto choice:{"base","probe","value"}){
        setenv("PS5LM_PAIR_FINAL",choice,1);
        std::list<std::shared_ptr<Checkpoint>> list;
        for(int n:{100,200,390,400,600,700}){
            auto x=std::make_shared<Checkpoint>();
            x->n_tokens=n;x->pinned=n==100;
            auto &t=*x->ssd11;t.state=1;t.sizes[0]=128;t.sizes[1]=64;
            if(n==390)t.used_final();
            list.push_back(x);
        }
        ps5lm_ssd::trim(list,5,600,200);
        const int expected=std::string(choice)=="value"?400:390;
        assert(list.size()==5);
        for(auto &x:list)assert(x->n_tokens!=expected && x->ssd11->bytes()==192);
    }
}
void tiles(){
    std::mt19937 rng(42);
    for(int n:{1,2,3,4,15,16,17,31,32,65,256}){
        std::vector<int32_t> ids(n*8),seen(n*8);
        for(int i=0;i<n;++i)for(int j=0;j<8;++j)ids[i*8+j]=(i+j)%13;
        bool ok=final23::groups(ids.data(),ids.size(),n,8,256,[&](final23::Tile t){
            assert(!seen[t.a]++);
            if(t.b==UINT32_MAX)return;
            assert(!seen[t.b]++ && ids[t.a]==ids[t.b]);
            for(int path:{0,1}){
                float x[33],y[33],w[33],out[66];
                for(int j=0;j<33;++j){x[j]=float(rng()%64);y[j]=float(rng()%32);w[j]=float(int(rng()%7)-3);}
                assert(!final23::pack(x,y,33,out,65,32,true));
                assert(!final23::pack(x,y,33,out,66,32,false));
                assert(!final23::pack(x,y,33,out,66,64,true));
                assert(final23::pack(x,y,33,out,66,32,true));
                float sum=0;
                for(int j=0;j<33;++j)sum+=w[j]*out[2*j+path];
                assert(sum==std::inner_product(w,w+33,path?y:x,0.f));
            }
        });
        assert(ok==(n>=16));
        for(int v:seen)assert(v==int(ok));
    }
}
int main(int argc,char**argv){
    assert(argc==2);model(argv[1]);perf();replay();tiles();
    puts("file hash cache, PLE, APR, microbatches and row grouping passed");
}
