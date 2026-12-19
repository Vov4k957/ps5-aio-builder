// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include "ps5lm-live2312.h"
#include "screen_final.hpp"
#include "ps5lm-trace.hpp"
#include "ps5lm-identity232.hpp"
#include "server-disk-io.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
#include <thread>

static void startup_tests(){
    using namespace restart2313;
    using namespace std::chrono_literals;
    Startup before;
    before.signal();
    assert(before.wait(0ms));
    before.signal();
    assert(!before.wait(0ms));
    Startup during;
    assert(!during.wait(1ms)); // periodic fallback, no signal
    std::thread worker([&]{std::this_thread::sleep_for(2ms);during.signal();});
    assert(during.wait(2s));
    worker.join();
    assert(!during.wait(0ms));
    auto good=[](const std::string &r){return valid_metrics(r,r.find("\r\n\r\n"));};
    const std::string m="\r\n\r\n# HELP llamacpp:requests_processing Number\nllamacpp:requests_processing 0\n";
    assert(good("HTTP/1.1 200 OK"+m));
    assert(good("HTTP/1.0 200 OK\r\n\r\nllamacpp:requests_processing 1\r\n"));
    assert(!good("HTTP/1.1 503 Loading"+m));
    assert(!good("HTTP/1.1 2000 Error"+m));
    assert(!good("HTTP/1.1 200 OK\r\n\r\n# HELP llamacpp:requests_processing 0\n"));
    assert(!good("HTTP/1.1 200 OK\r\n\r\nllamacpp:requests_processing 0"));
    assert(!good("HTTP/1.1 200 OK\r\n\r\nllamacpp:requests_processing -1\n"));
    assert(!good("HTTP/1.1 200 OK\r\n\r\nllamacpp:requests_processing bad\n"));
    assert(!good("") && !good("HTTP/1.1 200 OK"));
}
static void remote_load_tests(){
    using namespace screen_final;
    LoadPoll poll;
    assert(poll.due(0,false,true));
    assert(!poll.due(99999,false,true));
    assert(poll.due(100000,false,true));
    assert(!poll.due(200000,false,false)); // no extra polls under load
    assert(poll.due(200000,true,false));   // original busy rejection
    assert(!poll.due(200001,false,true));
    assert(poll.due(300000,false,true));
    const char *path="load-test";
    std::ofstream(path,std::ios::trunc).close();
    assert(!take_load(path,false));
    std::ofstream(path)<<"pack";
    assert(!take_load(path,false));
    std::ofstream(path,std::ios::app)<<"age\n";
    assert(take_load(path,false) && !take_load(path,false));
    std::ofstream(path)<<"legacy";
    assert(take_load(path,true) && !take_load(path,true));
    std::ofstream(path,std::ios::trunc).close();
    assert(take_load(path,true));
    assert(save_choice("choice.tmp","choice","package\n"));
    assert(!save_choice("missing/choice.tmp","choice","none\n"));
    std::string result;std::ifstream("choice")>>result;
    assert(result=="package" && !std::filesystem::exists("choice.tmp"));
    assert(save_choice("choice.tmp","choice","none\n"));
    std::ifstream("choice")>>result;
    assert(result=="none");
}

static void memory_status(){
    using namespace screen_final;
    using S=ps5lm::ServerState;
    pool23::View m;
    m.valid=m.complete=true;
    m.total=2048*pool23::MiB;
    m.free=1248*pool23::MiB;
    auto message=[&](S state,bool task=false,bool in_flight=false,bool fault=false,bool warn=false){
        char text[192];
        memory_message(text,m,model_status(state,task,in_flight,fault),warn);
        return std::string(text);
    };
    const std::string first="PS5LM · Свободно 1248 МБ\nСтатус — ";
    assert(message(S::loading)==first+"Загрузка модели");
    assert(message(S::ready)==first+"Готова к работе");
    assert(message(S::generating,true,true)==first+"Генерация ответа");
    assert(message(S::failed)==first+"Ошибка");
    assert(message(S::no_model)==first+"Модель выгружена");
    assert(message(S::ready,true)==first+"Генерация ответа");
    assert(message(S::ready,false,true)==first+"Готова к работе");
    assert(message(S::generating,false,true)==first+"Генерация ответа");
    assert(message(S::generating)==first+"Готова к работе");
    assert(message(S::generating,true,true,true)==first+"Ошибка");
    m.free=9*pool23::MiB;
    Alerts alerts;
    assert(message(S::ready,true,true,false,alerts.observe(m,0))==
        "PS5LM · Свободно 9 МБ (критически мало)\nСтатус — Генерация ответа");
    assert(!alerts.observe(m,1000));
    m.complete=false;
    assert(message(S::failed)=="PS5LM · Память недоступна\nСтатус — Ошибка");
    m.complete=true;m.valid=false;
    assert(message(S::loading)=="PS5LM · Память недоступна\nСтатус — Загрузка модели");
}
static void controls(){
    using namespace screen_final;
    for(bool visible:{false,true}){
        Gesture g;
        auto step=[&](int64_t t,bool down){return g.step(t,true,down,visible);};
        assert(step(0,true)==Event::none);
        assert(step(100000,false)==(visible?Event::confirm:Event::memory));
        for(int i=0;i<50;++i)assert(step(200000+100000*i,true)==Event::none);
        assert(step(5199999,true)==Event::none);
        assert(step(5200000,true)==(visible?Event::model:Event::menu));
        Gesture fresh;fresh.consume=true;
        for(int i=0;i<70;++i)assert(fresh.step(i*100000,true,true,!visible)==Event::none);
        assert(fresh.step(7100000,true,false,!visible)==Event::none && !fresh.consume);
        assert(step(5300000,false)==Event::none);
        assert(step(5400000,true)==Event::none);
        g.gap(6100000);
        assert(step(6200000,false)==Event::none);
        assert(step(6300000,true)==Event::none);
        assert(g.step(6400000,false,true,visible)==Event::none);
        assert(step(6500000,false)==Event::none);
        assert(save_switch("next.tmp","next",!visible));
        std::string next;std::ifstream("next")>>next;
        assert(menu_only(next,visible)==!visible && menu_only(next,!visible)==!visible);
        assert(!save_switch("missing/next.tmp","next",visible));
        assert(!std::filesystem::exists("next.tmp"));
    }
    assert(!menu_only("package",true) && menu_only("none",false));
    assert(menu_only("",true) && !menu_only("",false));
    using namespace restart2313;
    {Ticket a,b;assert(a.enter() && b.enter() && !reserve());}
    assert(reserve());
    {Ticket late;assert(!late.enter() && !reserve());}
    cancel();
    {Ticket again;assert(again.enter());}
    assert(single(std::vector<int>{0,6},0,6) && single(std::vector<int>{6},0,6));
    assert(!single(std::vector<int>{0},0,6) && !single(std::vector<int>{0,6,3},0,6));
}
static void menu(){
    using namespace profile11;
    std::filesystem::create_directory("menu");
    Profile p;p.open("menu");assert(p.commit());
    auto old=p.active;
    auto settings=p.page();
    settings.apply("PS5LM_SEED","109");
    settings.apply("PS5LM_MINP","0.05");
    settings.apply("--spec-draft-n-max","1");
    assert(p.stage(settings) && p.active==old && p.selected!=old);
    Profile screen;screen.open("menu",true);
    assert(screen.active==old && screen.selected==p.selected && !screen.trial);
    Profile trial;trial.open("menu");
    assert(trial.trial && trial.active==p.selected);
    Profile recovery;recovery.open("menu");
    assert(!recovery.trial && recovery.active==old);
    assert(recovery.stage(settings));
    Profile ready;ready.open("menu");
    assert(ready.trial && ready.commit());
    Profile read;read.open("menu",true);
    assert(read.active==p.selected && read.active==read.confirmed && !read.trial);
}
static void reasons(){
    using ps5lm_trace::Lookup;
    Lookup a,b,c,d;
    a.paired(300,300,300,0,false);
    b.paired(300,250,285,0,false);
    c.paired(300,300,319,300,true);
    d.consider(300,50,true,false);
    assert(std::string(a.outcome(false,0))=="exact_needs_checkpoint");
    assert(std::string(b.outcome(false,0))=="prefix_needs_checkpoint");
    assert(std::string(c.outcome(true,300))=="selected");
    assert(std::string(d.outcome(false,0))=="below_25pct");
}
static void identity(){
    using namespace identity232;
    using H=disk_fast_hasher;
    const U mode=H::active_mode_tag();
    std::filesystem::create_directories("app0/models");
    std::vector<Part> parts{{"app0/models/a.gguf",1,0},{"app0/models/b.gguf",2,1},{"app0/models/c.gguf",3,0}};
    const char*stamp="app0/ps5lm-pack.id";
    auto mark=[&](char ch){std::ofstream(stamp)<<"PS5LM13\n"<<std::string(32,ch)<<"\n";};
    auto write=[&](int i,char ch){
        std::ofstream(parts[i].path)<<std::string(block*(i+2)+37,ch);
        timespec zero[2]{};
        assert(!utimensat(AT_FDCWD,parts[i].path.c_str(),zero,0));
    };
    for(int i=0;i<3;++i)write(i,'a'+i);
    auto scan=[&](bool full,bool hit,bool marked=true){
        H h;
        Early<H> early;
        if(!full && !cached<H>("app0","record",mode))early.start(parts);
        const auto r=identify(parts,"record",mode,full,h,false,nullptr,&early,"app0");
        assert(r.ok && r.marked==marked && r.sealed==hit && r.stored==marked);
        assert(hit?(!early.start_us && !r.hashed && !r.bytes && r.reused==parts.size()):
                   (r.hashed==parts.size() && r.bytes && !r.reused));
        return h.checksum();
    };
    const auto original=scan(false,false,false);
    mark('1');
    assert(scan(false,false)==original);
    assert(cached<H>("app0","record",mode) && !cached<H>("app0","record",mode+1));
    assert(scan(false,true)==original && scan(true,false)==original && scan(false,true)==original);
    write(0,'x');mark('2');
    const auto replaced=scan(false,false);
    assert(replaced!=original && scan(false,true)==replaced);
    std::fstream damaged("record",std::ios::in|std::ios::out|std::ios::binary);
    damaged.seekp(-1,std::ios::end);damaged.put('!');damaged.close();
    assert(scan(false,false)==replaced);
    std::filesystem::resize_file("record",30);
    assert(scan(false,false)==replaced);
    std::ofstream(parts[2].path,std::ios::app)<<'x';
    assert(scan(false,false)!=replaced);
    parts.pop_back();scan(false,false);scan(false,true);
    std::swap(parts[0].path,parts[1].path);scan(false,false);
    mark('Z');scan(false,false,false);
    std::remove(stamp);scan(false,false,false);
    mark('3');scan(false,false);
    assert(!member({"app0/models/../a.gguf",1,0},"app0"));
    assert(!member({"/data/a.gguf",1,0},"app0"));
    std::filesystem::remove(parts[1].path);
    H h;Early<H> empty;
    assert(!identify(parts,"record",mode,false,h,false,nullptr,&empty,"app0").ok);
    assert(!std::filesystem::exists("record"));
}
int main(){startup_tests();remote_load_tests();controls();memory_status();menu();reasons();identity();}
