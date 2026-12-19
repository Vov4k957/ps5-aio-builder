// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include "ps5lm-live2312.h"
#include "ps5lm-identity232.hpp"
#include "ps5lm-inventory2311.hpp"
#include "server-disk-io.h"
#include <cassert>
#include <fstream>
#include <sys/stat.h>
#include <thread>

static void menu(){
    using namespace live2312;
    using namespace profile11;
    std::filesystem::create_directory("menu");
    Profile p;p.open("menu");assert(p.commit());
    const auto old=p.active;
    current=encode(old,1,false);
    const auto queued=current.load();
    assert(rev(queued)==1 && seed(queued)==42 && minp(queued)==1 && depth(queued)==3 && !limit(queued));
    struct SettingsMock{unsigned seed;float min_p;};
    capacity=3;minimum=1;
    for(auto seedStr:{"random","42","109","170121","170122"})
    for(auto pStr:{"default","0","0.05"}){
        auto newMap=old;
        newMap["PS5LM_SEED"]=seedStr;newMap["PS5LM_MINP"]=pStr;
        auto w=encode(newMap,2,false);
        SettingsMock a{16,.11f};apply(w,a);
        assert(a.seed==(seed(w)?seed(w):16));
        assert(a.min_p==(minp(w)==2?.05f:minp(w)==1?0:.11f));
    }
    auto m=old;
    assert(!prepare(old,m));
    m["PS5LM_SEED"]="109";m["PS5LM_MINP"]="0.05";m["--spec-draft-n-max"]="1";
    auto w=prepare(old,m);
    assert(rev(w)==2 && limit(w)==1 && seed(w)==109);
    Evidence ev;assert(ev.get(w)==-2);
    ev.set(queued,1);assert(ev.get(w)==-2);
    ev.set(w,-1);ev.set(queued,1);assert(ev.get(w)==-1);
    ev.set(w,0);assert(ev.get(w)==0);ev.set(w,1);assert(ev.get(w)==1);
    assert(ev.get(encode(old,3,false))==-2);
    capacity=0;assert(!prepare(old,m));capacity=3;
    minimum=2;assert(!prepare(old,m));minimum=1;
    m["--spec-draft-n-max"]="4";assert(!prepare(old,m));
    m["--spec-draft-n-max"]="1";m["-c"]="65536";assert(!prepare(old,m));
    m["-c"]=old.at("-c");
    Page page=p.page();
    for(const auto&kv:m)page.apply(kv.first,kv.second);
    assert(p.stage(page) && p.active==old && p.selected==m);
    p.active=p.selected;assert(p.commit());current=w;
    Profile read;read.open("menu");assert(read.active==m && !read.trial);
    assert(limit(prepare(m,old))==3);
    assert(!prepare(old,m));
    SettingsMock a{0,0},b{0,0};apply(queued,a);apply(current.load(),b);
    assert(a.seed==42 && a.min_p==0 && b.seed==109 && b.min_p==0.05f);
    auto cold=read.page();cold.apply("--spec-draft-n-max","4");assert(read.stage(cold));
    Profile attempt;attempt.open("menu");assert(attempt.trial && attempt.active==read.selected);
    Profile rollback;rollback.open("menu");assert(rollback.active==m && !rollback.trial);
    {Ticket first,second;assert(first.enter() && second.enter() && !reserve());}
    assert(reserve());
    {Ticket late;assert(!late.enter() && !reserve());}
    cancel();
    {Ticket newReq;assert(newReq.enter());}
    std::thread writer([&]{for(int i=0;i<100000;++i)current.store(i&1?w:queued);});
    for(int i=0;i<100000;++i){auto next=current.load();assert(next==w || next==queued);}
    writer.join();
}
static void identity(){
    using namespace identity232;
    using H=disk_fast_hasher;
    std::vector<Part> files{{"main",1,0},{"shard",2,1},{"draft",3,0}};
    timespec zero[2]{};
    auto write=[&](int i,char v){
        std::ofstream(files[i].path)<<std::string(block*(i+2)+37,v);
        assert(!utimensat(AT_FDCWD,files[i].path.c_str(),zero,0));
    };
    for(int i=0;i<3;++i)write(i,char('a'+i));
    auto verify=[&](bool full,Early<H>*early){
        H combined;
        auto res=identify(files,"idx",H::active_mode_tag(),full,combined,false,nullptr,early);
        assert(res.ok && !res.trusted && !res.stored && res.hashed==3 && res.reused==0);
        assert(res.bytes==block*9+111 && !std::filesystem::exists("idx"));
        return combined.checksum();
    };
    auto all=verify(true,nullptr);
    Early<H> early;early.start(files);
    assert(verify(false,&early)==all && early.consumed);
    Early<H> other;other.start(files);other.join();
    std::filesystem::rename("shard","saved");
    write(1,'Z');
    auto now=verify(false,&other);assert(!other.consumed && now!=all && now==verify(true,nullptr));
    Early<H> incomplete;incomplete.start(files);incomplete.join();
    std::filesystem::resize_file("main",0);
    H combined;
    assert(!identify(files,"idx",1,false,combined,false,nullptr,&incomplete).ok);
}
static void storage(){
    using namespace inventory2311;
    fs::create_directory("space");fs::create_directory("space/nested");
    std::string dir="space/";
    Header hdr{0x4B535953u,2,99,1,1,0,4,0,0,0,0,0};
    std::ofstream(dir+"sys_1.hdr",std::ios::binary).write(reinterpret_cast<char*>(&hdr),sizeof hdr).write("abcd",4);
    std::ofstream(dir+"sys_1.seq")<<"data";
    fs::create_symlink("sys_1.seq",dir+"link");
    assert(!mkfifo("space/pipe",0600));
    auto r=scan({dir,"","off",99,131075});
    assert(!r.errors && r.files==2 && r.sys==88 && r.old_headers==1 && r.legacy==88);
    assert(r.unclassified==88 && !r.current && !r.foreign);
    r=scan({dir,"missing","off",99,2});
    assert(r.current==88 && !r.legacy && r.dir_errors==1 && r.first_errno==ENOENT);
}
int main(){menu();identity();storage();}
