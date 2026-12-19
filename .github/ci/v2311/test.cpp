// SPDX-License-Identifier: GPL-3.0-or-later
#include "ps5lm-v23.h"
#include "ps5lm-exit2311.h"
#include "ps5lm-ssd.hpp"
#include "ps5lm-inventory2311.hpp"
#include <cassert>
#include <fstream>
#include <vector>

struct Point {
    int64_t n_tokens,pos_min,pos_max;
    int id_task=7;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11;
    explicit Point(int n):n_tokens(n),pos_min(n-1),pos_max(n-1),ssd11(std::make_shared<ps5lm_ssd::Ticket>()){
        ssd11->state=1;ssd11->sizes[0]=4;ssd11->sizes[1]=8;ssd11->n13=n;
    }
};
static void adjacent(int a,int b){
    auto cp=std::make_shared<Point>(a);
    std::list<std::shared_ptr<const Point>> points{cp};
    ps5lm_ssd::Pending<Point> pending;
    auto run=[&](int boundary,int last){
        return ps5lm_ssd::reuse_resume16(points,pending,7,16,a,last,2048,0,0,true,
            [&](int64_t n){return n==boundary;});
    };
    assert(run(0,b));assert(!run(a+1,b));assert(!run(0,a+17));
    cp->ssd11->state=0;assert(!run(0,b));
    points.push_front(std::make_shared<Point>(a-32));assert(run(0,b));
    cp->ssd11->state=-1;assert(!run(0,b));
    cp->ssd11->state=1;cp->ssd11->sizes[1]=0;assert(!run(0,b));
    cp->ssd11->sizes[1]=8;cp->pos_max=a;assert(!run(0,b));
}
static void calibration(){
    using namespace policy232;
    prices.reset(1);
    assert(prices.missing2311(ssd,300,296,1,1,1)==60);
    assert(prices.missing2311(ssd,300,0,1,1,1)==2);
    struct Rank {int past;bool wins(const Rank &b)const{return past>b.past;}};
    Rank a{296},b{272}; Candidate x{ssd,1000,1},y{ssd,1,1};
    bool calibrated=false;
    for(int i=0;i<3;i++)for(auto k:{prefill,ssd,rollback,park})prices.note(k,1,1);
    assert(prices.missing2311(ssd,300,296,1,1,1)==0);
    assert(!better(a,x,b,y,300,1,calibrated)&&calibrated);
    auto epoch=prices.generation2311;
    io.limit=true;assert(better(a,x,b,y,300,1,calibrated)&&!calibrated);
    prices.sync();assert(prices.generation2311==epoch+1&&prices.rates[ssd].n==0);
}
static void exits(){
    struct Token{int id;float logit;};Token rows[]={{1,5},{9,4},{3,2}};
    struct Candidates{Token *data;size_t size;} a{rows,3};
    using namespace exit2311;
    std::vector<std::vector<int>> ends{{9},{11,12},{13}};
    batch.begin(&a);batch.prepare(&a,ends,true,false);
    batch.observe("top-k",a);a.size=1;batch.observe("top-p",a);batch.selected(a);
    batch.accept(1,false);Report report;
    assert(!report.emit(1,1,&a)&&report.top==1&&report.p==0&&report.picked==0);
    batch.begin(&a);batch.prepare(&a,ends,true,false);batch.accept(11,false);
    batch.prepare(&a,ends,true,false);batch.accept(12,true);
    assert(!report.emit(1,11,&a)&&report.picked==1);
    assert(report.emit(1,12,&a)&&report.tokens==3);
    batch.begin(&a);assert(!report.emit(1,1,&a)&&report.missing==1);
    ps5lm22::Output o;o.valid=true;o.in=true;o.end=9;
    for(int i=0;i<6;++i)o.token(1);
    o.token(9);for(int i=0;i<64;++i)o.token(2);
    assert(o.thought==6&&o.other==64&&o.repeat==0&&o.blocks==0);
}
static void inventory(){
    using namespace inventory2311;
    for(auto d:{"sys","slots","disk"})fs::create_directory(d);
    for(unsigned i=1;i<=2;++i){
        Header h{0x4B535953,1,i,123,1,i==1?1u:0u,3,i==1?4u:0u,0,0,0,0};
        std::string name="sys/sys_"+std::to_string(i);
        std::ofstream(name+".hdr",std::ios::binary).write((const char*)&h,sizeof h).write("abcd",4);
        std::ofstream(name+".seq")<<"abc";
        if(i==1)std::ofstream(name+".dft.seq")<<"pair";
    }
    std::ofstream("sys/lost.seq")<<"xyz";
    std::ofstream("disk/test.seq")<<"123";
    std::ofstream("disk/test.chk")<<"4567";
    std::ofstream("disk/a.bin")<<"8";
    std::ofstream("slots/a.bin")<<"ab";
    auto r=scan({"sys","disk","slots",1,1});
    assert(!r.errors&&r.profiles==2&&r.current==91&&r.foreign==87&&r.unclassified==3);
    assert(r.disk==8&&r.checkpoints==4&&r.seq==3&&r.slots==2&&r.idx==1);
    fs::resize_file("sys/sys_1.dft.seq",2);
    r=scan({"sys","disk","slots",1,1});
    assert(r.current==0&&r.foreign==87&&r.unclassified==92);
    assert(fs::exists("sys/sys_1.seq"));
}
int main(){
    adjacent(260,268);adjacent(280,296);
    calibration();exits();inventory();
}
