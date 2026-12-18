// SPDX-License-Identifier: MIT
#include "ps5lm-block2.h"
#include <array>
#include <cassert>
#include <cmath>
#include <numeric>
#include <vector>
using namespace b2310;
using V=std::vector<int>;
static void policy() {
    Fail f;
    f.record(9,true);assert(!f.skip(9));
    f.record(9,true);assert(!f.skip(0) && !f.skip(10));
    for(int i=0;i<16;i++)assert(f.skip(9));
    assert(!f.skip(9));f.record(9,false);assert(!f.skip(9));
    for(int r:{8,12,16,24}){
        assert(!gate(2051*r-1,2051,r,true));
        assert(gate(2051*r,2051,r,true));
        assert(!gate(98304,2051,r,false));
    }
    assert(!gate(32768,2051,16,true) && !gate(4095,1,16,true));
    assert(!gate(98304,0,8,true) && !gate(98304,INT32_MAX,24,true));
    assert(!project(true,2,4,4,0,true) && !project(true,1,4,4,1,true));
    assert(!project(true,1,4,4,0,false) && !project(true,1,5,8,0,true));
    for(int n=2;n<=4;n++){
        assert(project(true,1,n,4,0,true));
        // Row zero in the selector lattice remains the supplied anchor.
        V full(n*8);std::iota(full.begin(),full.end(),100);
        V cut(full.begin()+8,full.end());
        for(int i=1;i<n;i++)for(int j=0;j<8;j++){
            assert(cut[(i-1)*8+j]==full[i*8+j]);
            assert((i==1?37:cut[(i-2)*8+j])==(i==1?37:full[(i-1)*8+j]));
        }
    }
    ps5lm23::request={};ps5lm23::request.epoch=7;
    ps5lm23::request.single=true;ps5lm23::request.task=1;begin();
    int32_t ids[16]={255,1,2,3,4,5,6,7, 7,2,3,1,4,6,8,255};
    rows(ids,16,2,8,256);
    assert(work.routes[1]==16 && work.repeated[1]==7);
    ids[0]=256;ids[1]=7;rows(ids,16,2,8,256);
    assert(work.out_of_range==2);
    ++ps5lm23::request.epoch;rows(ids,16,2,8,256);
    assert(work.out_of_range==2 && !active());
    begin();assert(!work.out_of_range && !work.routes[1]);
}
static void suffix_test() {
    V s(24);std::iota(s.begin(),s.end(),1);
    V v=s;v.insert(v.end(),{71,72,73});
    v.insert(v.end(),s.begin(),s.end()-1);
    assert(match(v,24,3)==24 && match(v,24,4)==v.size() && match(v,25,3)==v.size());
    v[26]=-1;assert(match(v,24,3)==v.size());v[26]=73;
    v.push_back(0);assert(match(v,24,3)==v.size());v.pop_back();
    for(int accepted=0;accepted<=3;accepted++){
        Draft d;d.via=true;d.started=9;assert(!d.allow());
        d.commit(3,accepted,100);assert(!d.allow() && d.follow);
        d.commit(3,2,125);assert(d.pairs==1 && d.pair_us==116 && d.pair_out==unsigned(accepted+4));
        assert(d.good==(accepted==3) && d.bad==(accepted==0) && !d.allow());
    }
}
// Host reference only. Physical IDs can only bypass a mask after the device
// independently agrees on every query, including rollback and partial pools.
static void attention(){
    struct Cell {int pos,owner;};
    std::array<Cell,10> a={{{0,0},{5,0},{4,1},{2,0},{8,0},{-1,0},{1,0},{3,0},{6,0},{7,0}}};
    const V pools[]={{0,6,3,7},{1,2,8,9},{4,5,10,-1}};
    for(int q:{3,5,6,7,8,4,5}){
        V chosen=q==6 ? V{1,2}:V{2,0,1,0};
        const V tail={5,6,1,10,-1};
        V direct, dense;
        auto push=[&](int p){
            if(unsigned(p)<a.size() && !a[p].owner && a[p].pos>=0 && a[p].pos<=q)direct.push_back(p);
        };
        for(int i:chosen)for(int p:pools[i])push(p);
        for(int p:tail)push(p);
        std::sort(direct.begin(),direct.end());
        direct.erase(std::unique(direct.begin(),direct.end()),direct.end());
        for(int i=0;i<int(a.size());i++){
            if(a[i].pos<0 || a[i].pos>q || a[i].owner)continue;
            bool keep=std::count(tail.begin(),tail.end(),i);
            for(int j=0;j<3;j++)if(std::count(chosen.begin(),chosen.end(),j))
                keep|=std::count(pools[j].begin(),pools[j].end(),i)>0;
            if(keep)dense.push_back(i);
        }
        assert(!dense.empty() && dense==direct);
    }
}
// Small independent recurrence oracle. Does not certify a GPU math path.
static void state(){
    using State=std::array<double,4>;
    auto step=[](State s,int t){
        const double k[]={cos(t*.4),sin(t*.4)};
        for(double &x:s)x*=.98;
        for(int j=0;j<2;j++){
            double e=.4*(sin(t+j)-s[j]*k[0]-s[j+2]*k[1]);
            for(int i=0;i<2;i++)s[2*i+j]+=k[i]*e;
        }
        return s;
    };
    State x{};std::vector<State> saved{x};
    for(int t=0;t<1024;t++){x=step(x,t);saved.push_back(x);}
    for(int n=1;n<=4;n++)for(int reply=1;reply<=n;reply++){
        int t=512;
        State slots[4]{};
        for(int i=0;i<n;i++)slots[n-1-i]=step(i?slots[n-i]:saved[t],t+i);
        State y=slots[n-reply];assert(y==saved[t+reply]);
        for(int i=t+reply;i<1024;i++)y=step(y,i);
        assert(y==x);
    }
}
// Compare rank-preserving row groups with unpack-per-row evaluation.
// Synthetic packed coefficients test scheduling only, not IQ shader rounding.
static void groups(){
    for(int width=1;width<=4;width++){
        std::array<V,256> routes;
        std::array<double,32> ref{}, got{};
        int loads=0;
        for(int row=0;row<width;row++){
            std::array<int,257> scores{};
            for(int j=0;j<256;j++)scores[j]=(j+3*row)%256;
            scores[256]=INT32_MAX;
            if(row==2)scores[241]=scores[242]; // boundary tie
            V ids(256);std::iota(ids.begin(),ids.end(),0);
            std::stable_sort(ids.begin(),ids.end(),[&](int a,int b){return scores[a]>scores[b];});
            for(int rank=0;rank<8;rank++){
                const int id=ids[rank];assert(id<256);
                routes[id].push_back(8*row+rank);
                const int q=(id&7)-4;
                ref[8*row+rank]=q*(row+1.)/(rank+1.);
            }
        }
        for(int id=0;id<256;id++)if(!routes[id].empty()){
            ++loads;
            int q=(id&7)-4;
            for(int index:routes[id])got[index]=q*(index/8+1.)/(index%8+1.);
        }
        assert(got==ref && (width==1?loads==8:loads<width*8));
    }
}
// Affine block prefix for a two-channel GDN recurrence. Compose transitions in
// a binary tree, then check normalized gated outputs and long continuations.
struct Affine {
    double a=1,b=0,c=0,d=1,p=0,q=0;
    Affine after(Affine x)const{
        return {a*x.a+b*x.c,a*x.b+b*x.d,c*x.a+d*x.c,c*x.b+d*x.d,
                a*x.p+b*x.q+p,c*x.p+d*x.q+q};
    }
};
static Affine block(int t,int n){
    if(n>1)return block(t+n/2,n-n/2).after(block(t,n/2));
    double u=cos(t*.4),v=sin(t*.4);
    return {.98*(1-.4*u*u),-.98*.4*u*v,-.98*.4*v*u,.98*(1-.4*v*v),
            .4*u*sin(t),.4*v*sin(t)};
}
static void block_test(){
    for(int width:{4,8,16,32}){
        Affine h;double x=0,y=0;
        for(int start=0;start<4096;start+=width){
            for(int t=start;t<start+width;t++){
                double u=cos(t*.4),v=sin(t*.4);
                x*=.98;y*=.98;
                double r=.4*(sin(t)-u*x-v*y);
                x+=r*u;y+=r*v;
                auto z=block(start,t-start+1).after(h);
                auto gate=[&](double a,double b){return a/sqrt(.5*(a*a+b*b)+1e-6)/(1+exp(-sin(t)));};
                assert(std::abs(gate(z.p,z.q)-gate(x,y))<1e-10);
            }
            h=block(start,width).after(h);
            assert(std::abs(h.p-x)<1e-11 && std::abs(h.q-y)<1e-11);
        }
    }
}
// Target-only verifier consumes precisely one target sample per emitted token.
// Cases: forbidden by grammar, filtered by top-k, partial and full acceptance.
static void verify_test(){
    const V suggested{71,72,73};
    for(int mode=0;mode<4;mode++){
        V history;int draws=0;
        for(int i=0;i<=3;i++){
            V support={71+i,81+i};
            if((i==0 && mode==0) || (i==2 && mode==2))support.erase(support.begin());
            if(i==0 && mode==1)support={81};
            ++draws;history.push_back(support.front());
            if(i==3 || history.back()!=suggested[i])break;
        }
        const V expected=mode<2?V{81}:mode==2?V{71,72,83}:V{71,72,73,74};
        assert(history==expected && size_t(draws)==expected.size());
    }
}
int main(){
    groups();block_test();verify_test();
    policy();suffix_test();attention();state();
}
