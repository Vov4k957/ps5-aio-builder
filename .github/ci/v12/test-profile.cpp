// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include "package.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sys/stat.h>
using namespace profile11;
namespace fs=std::filesystem;
int main() {
    char temp[]="/tmp/ps5lm-menu-XXXXXX";
    assert(mkdtemp(temp));
    const fs::path dir(temp);
    const std::string state=(dir/"menu-state.json").string(), snap=(dir/"menu-snapshot.json").string();
    auto boot=[&](){Profile p;p.open(temp);return p;};
    auto read=[](const fs::path &p){std::ifstream f(p);return std::string(std::istreambuf_iterator<char>(f),{});};
    auto mode=[](const std::string &name){struct stat st{};assert(::stat(name.c_str(),&st)==0);return st.st_mode&0777;};
    const auto factory=factory_menu();
    auto p=boot();
    assert(valid_menu(factory) && p.active==factory && !p.trial && !p.recovered && fs::is_empty(dir));
    const auto log=(dir/"llama.log").string();
    assert(keep_previous_log(log));
    std::ofstream(log)<<"abort";
    assert(keep_previous_log(log) && read(log+".previous")=="abort" && !fs::exists(log));
    std::ofstream(log)<<"";
    assert(keep_previous_log(log) && read(log+".previous")=="abort");
    std::ofstream(log)<<"new";
    assert(keep_previous_log(log) && read(log+".previous")=="new");
    const auto empty_ui=ps5lm::load_settings((dir/"settings.json").c_str());
    auto first=p;
    first.active["--spec-type"]="draft-dflash2";
    first.selected=first.active;
    assert(first.prepare_first_draft() && first.trial);
    auto fallback=first.active;
    fallback["--spec-type"]="none";
    assert(boot().active==fallback);
    assert(first.commit() && boot().active==first.active);
    auto known=boot();
    assert(known.prepare_first_draft() && !known.trial && boot().active==first.active);
    fs::remove(state);
    assert(p.commit() && mode(state)==0600);
    for(const auto &entry:entries) {
        const auto choices=p.page().choices(entry);
        assert(!choices.empty() && choices.size()<=8);
        assert(std::find(choices.begin(),choices.end(),factory.at(entry.key))!=choices.end());
    }
    // Signed-off console configuration. Run it even after factory defaults change.
    auto base=factory;
    for(const auto &[key,v]:Map{{"-c","98304"},{"--moe-stream","on"},{"--moe-cache-mib","7680"},
            {"--spec-type","draft-dflash2"},{"--spec-draft-n-max","3"},{"--mmproj","off"},
            {"--cache-disk","/data/PS5LM/disk-cache/"},{"--ctx-checkpoints","16"},
            {"--slot-save-path","/data/PS5LM/slot-test-1213/"},{"-b","auto"},
            {"LLAMA_STREAM_TOK_EMBD","1"},{"LLAMA_STREAM_ROWS","1"},{"GGML_VK_PRERECORD","auto"}})
        base[key]=v;
    assert(valid_menu(base));
    auto runtime=server_args(base,"/data/PS5LM");
    auto envs=environment(base);
    assert(envs==Lines({"LLAMA_STREAM_ROWS=1","LLAMA_STREAM_TOK_EMBD=1"}));
    package10::Package pkg;
    pkg.model.path="main.gguf"; pkg.model.arch="qwen4exp"; pkg.model.n_embd=2048;
    auto args=package10::resolve(runtime,pkg.model);
    assert(!package10::configure_draft(args,pkg,"draft-dflash2"));
    assert(std::count(args.begin(),args.end(),"--spec-type")==0);
    pkg.drafts={"draft.gguf"};
    assert(package10::configure_draft(args,pkg,"draft-dflash2"));
    auto val=[&](std::string key){
        assert(std::count(args.begin(),args.end(),key)==1);
        auto it=std::find(args.begin(),args.end(),key);
        assert(++it!=args.end());return *it;
    };
    assert(val("-m")=="main.gguf" && val("-c")=="98304" && val("--moe-cache-mib")=="7680");
    assert(val("--spec-draft-model")=="draft.gguf" && val("--spec-draft-n-max")=="3");
    assert(val("--ctx-checkpoints")=="16" && val("--cache-disk")=="/data/PS5LM/disk-cache/");
    assert(std::count(args.begin(),args.end(),"--moe-stream")==1);
    assert(!std::count(args.begin(),args.end(),"-b") && !std::count(args.begin(),args.end(),"--mmproj"));
    for(const auto &s:server_args(base,"/download0/PS5LM")) assert(s.rfind("/data/",0)!=0);
    // Old inputs and edited exports must never become configuration.
    fs::create_directory(dir/"config");
    for(auto name:{"app-args.txt","app-args.txt.v11-ok","app-args.txt.v12-boot","config/app-args.txt","env.txt","config/env.txt"})
        std::ofstream(dir/name)<<"-c\n16384\nLLAMA_STREAM_ROWS=0\n";
    std::ofstream(snap)<<"{\"menu\":{\"-c\":\"16384\"}}";
    assert(boot().active==factory);
    auto edit=p.page();
    edit.apply("-c",factory.at("-c")=="65536"?"98304":"65536");
    assert(p.stage(edit));
    edit.apply("LLAMA_STREAM_ROWS",factory.at("LLAMA_STREAM_ROWS")=="0"?"1":"0");
    assert(p.stage(edit) && p.active==factory);
    assert(p.publish("pending",empty_ui.sounds,empty_ui.tools,empty_ui.introspect,
                     empty_ui.scratch_limit_gib,empty_ui.report_kernel_log));
    auto exported=nlohmann::json::parse(read(snap));
    assert(exported.at("menu").get<Map>()==p.selected && exported.at("phase")=="pending" && mode(snap)==0644);
    auto trial=boot(); assert(trial.trial && trial.active==p.selected);
    auto rollback=boot(); assert(rollback.active==factory && !rollback.trial);
    assert(rollback.stage(edit)); auto success=boot(); assert(success.commit());
    auto saved=boot();assert(saved.active==p.selected && !saved.trial);
    auto previous=read(state);
    auto bad=saved.page();bad.apply("--not-an-option","1");assert(!saved.stage(bad));
    bad=saved.page();bad.apply("-c","999");assert(!saved.stage(bad));
    assert(read(state)==previous);
    auto ram=saved.page();ram.apply("--cache-disk","off");assert(saved.stage(ram));
    assert(std::stoi(saved.selected.at("--ctx-checkpoints"))<=2);
    assert(fs::create_directory(state+".new"));
    assert(!saved.stage(edit) && boot().active==saved.active);
    fs::remove(state+".new");
    std::ofstream(state)<<"truncated";
    auto recovered=boot();assert(recovered.recovered && recovered.active==factory);
    assert(read(dir/"app-args.txt")=="-c\n16384\nLLAMA_STREAM_ROWS=0\n");
    assert(read(dir/"env.txt")==read(dir/"app-args.txt"));
    fs::remove_all(dir);
    std::cout<<"Menu: first run, GGUF paths, no legacy inputs, pending edits, recovery and FTP export passed\n";
}
