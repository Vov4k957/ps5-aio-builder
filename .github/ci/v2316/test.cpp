// SPDX-License-Identifier: GPL-3.0-or-later
#include "ps5lm-identity232.hpp"
#include "server-disk-io.h"
#include <cassert>
#include <fstream>
#include <filesystem>
#include <iostream>

int main(){
    using namespace identity232;
    namespace fs=std::filesystem;
    using H=disk_fast_hasher;
    const U mode=H::active_mode_tag();
    const char *stamp="app0/ps5lm-pack.id";
    fs::create_directories("app0/models");
    auto mark=[&](char c){std::ofstream(stamp)<<"PS5LM13\n"<<std::string(32,c)<<"\n";};
    const Part main{"app0/models/main.gguf",1,0}, ple{"app0/models/ple.gguf",2,1},
        draft{"app0/models/draft.gguf",3,0}, proj{"app0/models/proj.gguf",4,0},
        alt{"app0/models/alt.gguf",3,0}, shard{"app0/models/more.gguf",2,2};
    auto write=[](Part p,char c){
        std::ofstream(p.path)<<std::string(2*block+p.role,c);
        timespec zero[2]{};
        assert(!utimensat(AT_FDCWD,p.path.c_str(),zero,0));
    };
    for(auto p:{main,ple,draft,proj,alt,shard})write(p,char('a'+p.role));
    using Parts=std::vector<Part>;
    const Parts on{main,ple,draft},off{main,ple};
    auto scan=[&](const Parts&parts,bool full,U reused,U hashed,const char *why){
        H h;
        Early<H> early;
        if(!full && !cached<H>("app0","cache",mode))early.start(parts);
        const auto r=identify(parts,"cache",mode,full,h,false,nullptr,&early,"app0");
        assert(r.ok && r.reused==reused && r.hashed==hashed && r.stored==r.marked);
        assert(std::string(r.reason)==why);
        if(reused)assert(!early.start_us && !r.parallel2311);
        if(!hashed)assert(r.sealed && r.bytes==0);
        if(hashed==1)assert(!r.sealed && r.bytes==fs::file_size(draft.path));
        return h.checksum();
    };
    mark('1');
    const auto on_id=scan(on,false,0,3,"package_miss");
    for(int i=0;i<3;++i){
        assert(scan(off,false,2,0,"draft_off")!=on_id);
        assert(scan(on,false,3,0,"package_hit")==on_id);
    }
    auto off_id=scan(off,false,2,0,"draft_off");
    assert(scan(off,true,0,2,"full")==off_id);
    assert(scan(off,false,2,0,"package_hit")==off_id);
    assert(scan(on,false,2,1,"draft_add")==on_id);
    assert(scan(on,true,0,3,"full")==on_id);
    assert(scan(off,false,2,0,"draft_off")==off_id);
    scan({main,ple,alt},false,0,3,"package_miss");
    scan({main,ple,shard,proj},false,0,4,"package_miss");
    auto p=scan({main,ple,shard,draft,proj},false,4,1,"draft_add");
    auto q=scan({main,ple,shard,proj},false,4,0,"draft_off");
    assert(scan({main,ple,shard,draft,proj},true,0,5,"full")==p);
    assert(scan({main,ple,shard,proj},true,0,4,"full")==q);
    scan(on,false,0,3,"package_miss");
    scan({Part{ple.path,1,0},{main.path,2,1}},false,0,2,"package_miss");
    scan(on,false,0,3,"package_miss");
    std::ofstream(ple.path,std::ios::app)<<"x";
    scan(off,false,0,2,"package_miss");
    scan(on,false,2,1,"draft_add");
    mark('2');write(main,'x');
    assert(scan(off,false,0,2,"package_miss")!=off_id);
    fs::resize_file("cache",30);
    scan(on,false,0,3,"package_miss");
    std::fstream f("cache",std::ios::binary|std::ios::out|std::ios::in);
    f.seekp(-1,std::ios::end);f.put('!');f.close();
    scan(off,false,0,2,"package_miss");
    mark('Z');scan(on,false,0,3,"unmarked");
    fs::remove(stamp);scan(off,false,0,2,"unmarked");
    mark('3');scan(on,false,0,3,"package_miss");
    fs::remove(ple.path);
    H h;
    assert(!identify(off,"cache",mode,true,h,false,nullptr,(Early<H>*)nullptr,"app0").ok);
    assert(!fs::exists("cache"));
    std::cout<<"DFlash2 transitions, full verification, optional projector and invalidation OK\n";
}
