// SPDX-License-Identifier: GPL-3.0-or-later
#include "profile11.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <unistd.h>
using namespace profile11;
namespace fs=std::filesystem;
int main(){
    const auto d=fs::temp_directory_path()/("v11profile-"+std::to_string(getpid()));
    assert(fs::create_directory(d));assert(fs::create_directory(d/"pkg"));
    const std::string a=d/"app-args.txt",e=d/"env.txt",pkg=(d/"pkg").string()+"/";
    auto boot=[&](){ Profile p;p.open(a,e,pkg);return p;};
    const Lines ssd={"--cache-disk","/data/PS5LM/disk-cache/","--cache-disk-mib","8192"};
    auto launch_map=[&](Lines l, Map edits={}){return parse(launch(l,edits,false,true),false);};
    assert(launch_map(ssd).at("--ctx-checkpoints")=="16");
    assert(launch_map(ssd).at("--checkpoint-min-step")=="2048");
    auto manual=ssd;
    manual.insert(manual.end(),{"-ctxcp","2","-cms","4096"});
    assert(launch_map(manual).at("--ctx-checkpoints")=="2");
    assert(launch_map(manual).at("--checkpoint-min-step")=="4096");
    assert(!launch_map(ssd,{{"--cache-disk","off"}}).count("--cache-disk"));
    auto automatic=parse(launch({"-ctxcp","1"}, {},true,true),false);
    assert(automatic.at("--ctx-checkpoints")=="16" && automatic.at("--cache-disk-mib")=="8192");
    Page menu;menu.effective=automatic;
    assert(menu.point_limit()==16 && menu.choices(entries[1]).back()=="16");
    for (const auto &entry:entries) {
        const auto choices=menu.choices(entry);
        assert(!choices.empty() && choices.size()<=8);
    }
    menu.apply("--cache-disk","off");assert(menu.point_limit()==2);
    assert(menu.choices(entries[1])==Lines({"0","1","2"}));
    menu.apply("--ctx-checkpoints","0");assert(menu.point_limit()==0);
    auto fresh=boot();assert(fresh.args.raw.empty() && fresh.vars.raw.empty() && !fs::exists(a));
    std::ofstream(pkg+"app-args.txt")<<"-c\n32768\n";
    std::ofstream(pkg+"env.txt")<<"LLAMA_STREAM_ROWS=0\n";
    auto p=boot();assert(p.page().value("-c")=="32768" && p.page().locked.count("LLAMA_STREAM_ROWS"));
    std::ofstream(a)<<"# manual\r\n--ctx-size\r\n98304\r\n-ctxcp\n2\n--no-cache-idle-slots\n--cache-disk\n/data/PS5LM/disk-cache/\n--custom\nx\n";
    std::ofstream(e)<<"LLAMA_STREAM_ROWS=1\nLLAMA_STREAM_TOK_EMBD=1\n";
    p=boot();auto ui=p.page();assert(ui.locked.count("-c") && ui.value("--ctx-checkpoints")=="2");
    assert(ui.value("--cache-idle-slots")=="off");
    assert(ui.choices(entries[0]).empty());
    ui.apply("-c","65536");assert(ui.edit.empty() && p.commit());
    fs::remove(a);
    p=boot();ui=p.page();
    assert(!ui.locked.count("-c") && ui.locked.count("LLAMA_STREAM_ROWS") && ui.value("-c")=="98304" && !fs::exists(a));
    auto contexts=ui.choices(entries[0]);
    assert(std::find(contexts.begin(),contexts.end(),"65536")!=contexts.end());
    ui.apply("-c","65536");ui.apply("--ctx-checkpoints","16");ui.apply("--cache-idle-slots","on");
    assert(p.stage(ui));
    auto trial=boot();assert(trial.page().value("-c")=="65536" && !fs::exists(a));
    auto rollback=boot();assert(rollback.page().value("-c")=="98304");
    assert(rollback.stage(ui));trial=boot();assert(trial.commit());
    p=boot();ui=p.page();
    assert(ui.value("-c")=="65536" && ui.value("--ctx-checkpoints")=="16");
    auto lines=p.args.lines();
    assert(std::count(lines.begin(),lines.end(),"-c")==1);
    assert(std::count(lines.begin(),lines.end(),"--ctx-size")==0);
    assert(std::count(lines.begin(),lines.end(),"--cache-idle-slots")==1);
    assert(std::count(lines.begin(),lines.end(),"--custom")==1);
    fs::remove(e);p=boot();ui=p.page();
    assert(ui.locked.empty() && ui.value("LLAMA_STREAM_ROWS")=="1");
    ui.apply("LLAMA_STREAM_ROWS","0");assert(p.stage(ui));
    p=boot();assert(p.commit() && p.vars.lines().back()=="LLAMA_STREAM_ROWS=0");
    std::ofstream(a)<<"--ctx-size=98304\n";p=boot();
    assert(p.page().locked.count("-c") && p.page().value("-c")=="98304");
    assert(p.commit());
    std::ofstream(e)<<"broken";std::ofstream(a)<<"";
    auto broken=boot();assert(broken.vars.read_error && broken.args.read_error && !broken.commit());
    fs::remove(e);fs::remove(a);
    auto again=boot();assert(again.page().value("-c")=="98304" && again.page().value("LLAMA_STREAM_ROWS")=="0");
    assert(!fs::exists(a) && !fs::exists(e));
    fs::remove_all(d);
    std::cout<<"Config: package, manual, independent locks, last-good, trial rollback and invalid reads OK\n";
}
