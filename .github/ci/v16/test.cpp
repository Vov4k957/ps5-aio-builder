// SPDX-License-Identifier: MIT
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <condition_variable>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <cstring>

namespace fs=std::filesystem;
using namespace ps5lm_ssd;
#include "pins.inc" // V14 full-list test and the same Point interface
using Points=std::list<std::shared_ptr<const Point>>;

enum class Fault { none, unavailable, begin, send, end, size, rename };
static Fault fault;
static std::mutex mu;
static std::condition_variable cv;
static int block=-1, sends, aborts;
static bool paused, proceed;
static void pause_at(int op) {
    if (block!=op) return;
    std::unique_lock<std::mutex> lock(mu);
    paused=true; cv.notify_all();
    cv.wait(lock,[]{return proceed;});
}

// Model synchronous 226, partial acceptance and a remote file with the
// wrong length. The wire test separately uses the actual title and sockets.
extern "C" int ps5lm_checkpoint_stream(void **h,int op,const char *path,const void *data,size_t size) noexcept {
    if (!op) {
        if (fault==Fault::unavailable) return -1;
        *h=std::fopen(path,"wb");
        assert(*h);
        if (fault==Fault::begin) {
            std::fclose((FILE*)*h); *h=nullptr; return 0;
        }
        pause_at(0);
        return 2121;
    }
    auto f=(FILE*)*h;
    assert(f);
    if (op==1) {
        ++sends;
        if (fault==Fault::send && sends==2) return 0;
        const size_t n=size-(fault==Fault::size && sends==1);
        assert(std::fwrite(data,1,n,f)==n);
        if (sends==1) pause_at(1);
        return 1;
    }
    assert(std::fclose(f)==0);
    *h=nullptr;
    if (op==3) {++aborts;return 1;}
    pause_at(2);
    return fault==Fault::end?0:1;
}

static std::shared_ptr<Point> point(int n=56548) {
    auto p=std::make_shared<Point>();
    p->n_tokens=n; p->pos_min=p->pos_max=n-1;
    p->data_tgt={1,2,3}; p->data_dft={4,5}; p->data_spec={6};
    return p;
}
static Points full(Writer &w) {
    Points points;
    for (int i=0;i<16;++i) {
        auto p=point(56244-(15-i)*2048);
        p->pinned=i==0;
        assert(w.post(*p,"old-"+std::to_string(i)));
        w.finish();
        assert(p->ssd11->state==1);
        points.push_back(p);
    }
    return points;
}
static void faults() {
    Writer w;
    auto points=full(w);
    const auto old=points;
    for (auto mode:{Fault::begin,Fault::send,Fault::end,Fault::size,Fault::rename}) {
        fault=mode; sends=aborts=0;
        auto p=point();
        Pending<Point> stage;
        if (mode==Fault::rename) fs::create_directory("fail.chk");
        w.post(*p,"fail.chk");
        stage.start(p,16,56680,56548);
        w.finish(); stage.poll(points);
        assert(p->ssd11 && p->ssd11->state==-1 && !p->ssd11->owns_file);
        assert(stage.empty() && points==old && !fs::exists("fail.chk.part"));
        assert(aborts==(mode==Fault::send));
        p.reset();
        if (mode==Fault::rename) assert(fs::remove("fail.chk"));
        assert(!fs::exists("fail.chk") && w.bytes()==16*6);
        assert(w.read<Point>(points.back())->data_dft.at(1)==5);
    }
    fault=Fault::unavailable;
    auto p=point();
    assert(w.post(*p,"direct.chk"));
    w.finish();
    assert(w.read<Point>(p)->data_spec.at(0)==6);
    fault=Fault::none;
}

// Freeze at open, in the first chunk, or during completion, then release
// metadata on the server thread. Never race by sleeping for a fixed time.
static void cancellation(int op,bool shared) {
    Writer w;
    auto points=full(w);
    const auto old=points;
    const auto parked=points;
    Pending<Point> stage;
    auto p=point();
    p->data_tgt.resize(2*chunk15+9,77);
    block=op; sends=aborts=0; paused=proceed=false;
    assert(w.post(*p,"new.chk"));
    stage.start(p,16,56680,56548);
    const auto ticket=p->ssd11;
    auto clone=shared?p:nullptr;
    p.reset();
    {
        std::unique_lock<std::mutex> lock(mu);
        assert(cv.wait_for(lock,std::chrono::seconds(5),[]{return paused;}));
        assert(w.busy() && w.skip(true,false,false));
        stage.poll(points);
        assert(!stage.empty() && points==old);
        stage.reset(op==0?"clear":op==1?"release":"abort");
        assert(ticket->cancelled()!=shared);
        proceed=true;
    }
    cv.notify_all(); w.finish(); block=-1;
    stage.poll(points);
    assert(points==old && stage.empty() && !w.busy() && !fs::exists("new.chk.part"));
    assert(!ps5lm13::memory().ckpt_write && w.read<Point>(parked.back())->data_tgt.at(0)==1);
    if (!shared) {
        assert(ticket->state==-1 && !fs::exists("new.chk"));
        assert(sends==(op==0?0:op==1?1:5) && aborts==(op==2?0:1));
    } else {
        assert(ticket->state==1 && !ticket->cancel());
        assert(w.read<Point>(clone)->data_tgt.at(chunk15)==77);
    }
}
static void reuse() {
    Writer w;
    auto points=full(w);
    auto p=point();
    Pending<Point> pending;
    assert(w.post(*p,"resume.chk")); w.finish();
    pending.start(p,16,56680,56548);
    auto check=[&](int tail=56676,int sys=0,int anchor=0,int user=0,int task=7){
        return reuse_resume16(points,pending,task,16,56548,tail,2048,sys,anchor,true,
                             [=](int64_t n){return n==user;});
    };
    p->ssd11->state=0; // publication not yet visible to the server
    assert(check() && !check(56548) && !check(56805));
    assert(!check(56676,56676) && !check(56676,0,56600) && !check(56676,0,0,56650));
    assert(!check(56676,0,0,0,99));
    auto previous=points.back();
    previous->ssd11->state=-1;
    assert(!check());
    previous->ssd11->state=1;
    p->ssd11->sizes[1]=0; assert(!check()); p->ssd11->sizes[1]=2;
    p->ssd11->state=-1; assert(!check());
    p->ssd11->state=1;
    pending.poll(points);
    assert(check() && points.size()==16 && points.back()==p && pending.empty());
    assert(w.read<Point>(points.back())->data_dft.at(0)==4);
    points.pop_front(); assert(!check());
    // An after-rename winner cannot be cancelled even before state=1.
    Ticket published; assert(published.reserve_publish() && !published.cancel());
    Ticket discarded; assert(discarded.cancel() && !discarded.reserve_publish());
    auto never=point();
    auto t=std::make_shared<Ticket>(); t->path="never.chk"; t->cancel();
    const char *why=nullptr;
    assert(!io(t,*never,false,why) && !std::strcmp(why,"cancelled"));
    assert(!fs::exists("never.chk.part"));
}
int main() {
    pins();
    faults();
    for (int op:{0,1,2}) cancellation(op,false);
    cancellation(1,true);
    reuse();
    for (const auto &f:fs::directory_iterator(".")) assert(f.path().extension()!=".part");
    assert(!fs::exists("new.chk") && !fs::exists("resume.chk") && !fs::exists("old-15"));
}
