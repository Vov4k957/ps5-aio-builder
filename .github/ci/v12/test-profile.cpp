// SPDX-License-Identifier: GPL-3.0-or-later
#include "profile11.hpp"
#include "context_v5.hpp"
#include <cassert>
#include <filesystem>
#include <iostream>
#include <sys/stat.h>
using namespace profile11;
namespace fs=std::filesystem;
int main() {
    auto root=fs::temp_directory_path()/("v12edit-"+std::to_string(getpid()));
    assert(fs::create_directory(root));
    const auto a=(root/"app-args.txt").string(), e=(root/"env.txt").string();
    auto boot=[&](){ Profile p; p.open(a,e,root.string()+"/missing/"); return p; };
    auto read=[](const std::string &name){return v5::read_config(name);};
    auto mode=[](const std::string &name){
        struct stat st{};
        assert(::stat(name.c_str(),&st)==0);
        return st.st_mode & 0777;
    };
    const std::string text="# keep\r\n--ctx-size\r\n98304\r\n-ctxcp\n# comment\n2\n--ctx-checkpoints=2\n"
        "--cache-disk\n/data/PS5LM/disk-cache/\n--moe-stream\n--custom\nwhatever\n";
    const std::string env="# env\nLLAMA_STREAM_ROWS=0\nGGML_VK_PRERECORD=0\n";
    auto none=boot();
    assert(!fs::exists(a) && !fs::exists(e));
    assert(v5::save(a,text) && v5::save(e,env));
    assert(::chmod(a.c_str(),0644)==0 && ::chmod(e.c_str(),0600)==0);
    auto p=boot(); auto page=p.page();
    for(const auto &item:entries) assert(!page.choices(item).empty() && page.choices(item).size()<=8);
    assert(page.point_limit()==2 && page.number("-c",0)==98304 && p.commit());
    page.apply("--ctx-checkpoints","16");assert(p.stage(page));
    assert(read(a).find("-ctxcp")==std::string::npos && read(a).find("--ctx-checkpoints=")==std::string::npos);
    page.apply("-c","65536");assert(p.stage(page));
    page.apply("--spec-type","draft-dflash2");assert(p.stage(page));
    page.apply("--spec-draft-n-max","3");assert(p.stage(page));
    page.apply("GGML_VK_PRERECORD","1");assert(p.stage(page));
    assert(mode(a)==0644 && mode(e)==0600);
    assert(mode(a+".v12-before")==0600 && mode(a+".v12-pending")==0600);
    assert(read(a).find("# keep\r\n# comment\n")!=std::string::npos);
    assert(read(a).find("--custom\nwhatever\n")!=std::string::npos);
    auto trial=boot();auto ui=trial.page();
    assert(ui.number("-c",0)==65536 && ui.point_limit()==16 && ui.value("--spec-type")=="draft-dflash2");
    assert(ui.value("GGML_VK_PRERECORD")=="1" && ui.value("LLAMA_STREAM_ROWS")=="0");
    auto rollback=boot(); assert(read(a)==text && read(e)==env && rollback.commit());
    assert(mode(a)==0644 && mode(e)==0600 && mode(a+".v11-ok")==0600);
    assert(::chmod(e.c_str(),0664)==0);
    assert(rollback.stage(page)); auto success=boot(); assert(success.commit());
    assert(mode(a)==0644 && mode(e)==0664 && mode(e+".v11-ok")==0600);
    p=boot(); assert(p.page().value("--spec-type")=="draft-dflash2");
    auto edit=p.page(); edit.apply("--spec-type","none");
    std::ofstream(a,std::ios::app)<<"--ctx-size\n131072\n";
    assert(p.stage(edit));
    auto manual=read(a); assert(manual.find("draft-dflash2")==std::string::npos);
    std::ofstream(a,std::ios::app)<<"-c\n32768\n";
    edit.apply("-c","16384");assert(!p.stage(edit));
    p=boot();assert(p.page().number("-c",0)==32768 && p.commit());
    edit=p.page();
    edit.apply("--moe-stream","off");const auto before=read(a);
    assert(fs::create_directory(a+".v12-write"));
    assert(!p.stage(edit) && read(a)==before);
    fs::remove(a+".v12-write");
    assert(p.stage(edit) && read(a).find("--moe-stream")==std::string::npos);
    auto active=boot(); std::ofstream(a,std::ios::app)<<"--ctx-size\n65536\n";
    assert(boot().page().number("-c",0)==65536);
    // A working snapshot can seed a missing text file. Ignore an abandoned
    // temporary file's mode and do not publish the private snapshot itself.
    fs::remove(a);
    auto from_saved=boot();
    auto next=from_saved.page(); next.apply("-c","16384");
    assert(v5::save(a+".v12-write","stale") && ::chmod((a+".v12-write").c_str(),0600)==0);
    assert(from_saved.stage(next));
    assert(mode(a)==0644 && mode(a+".v12-before")==0600);
    fs::remove_all(root);
    std::cout<<"V12 controller edits, aliases, conflict protection, rollback and file priority passed\n";
}
