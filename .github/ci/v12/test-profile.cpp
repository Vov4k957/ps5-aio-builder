// SPDX-License-Identifier: GPL-3.0-or-later
#include "profile11.hpp"
#include "context_v5.hpp"
#include <cassert>
#include <filesystem>
#include <iostream>
using namespace profile11;
namespace fs=std::filesystem;
int main() {
    auto root=fs::temp_directory_path()/("v12edit-"+std::to_string(getpid()));
    assert(fs::create_directory(root));
    const auto a=(root/"app-args.txt").string(), e=(root/"env.txt").string();
    auto boot=[&](){ Profile p; p.open(a,e,root.string()+"/missing/"); return p; };
    auto read=[](const std::string &name){return v5::read_config(name);};
    const std::string text="# keep\r\n--ctx-size\r\n98304\r\n-ctxcp\n# comment\n2\n--ctx-checkpoints=2\n"
        "--cache-disk\n/data/PS5LM/disk-cache/\n--moe-stream\n--custom\nwhatever\n";
    const std::string env="# env\nLLAMA_STREAM_ROWS=0\nGGML_VK_PRERECORD=0\n";
    auto none=boot();
    assert(!fs::exists(a) && !fs::exists(e));
    assert(v5::save(a,text) && v5::save(e,env));
    auto p=boot(); auto page=p.page();
    for(const auto &item:entries) assert(!page.choices(item).empty() && page.choices(item).size()<=8);
    assert(page.point_limit()==2 && page.number("-c",0)==98304 && p.commit());
    page.apply("--ctx-checkpoints","16");assert(p.stage(page));
    assert(read(a).find("-ctxcp")==std::string::npos && read(a).find("--ctx-checkpoints=")==std::string::npos);
    page.apply("-c","65536");assert(p.stage(page));
    page.apply("--spec-type","draft-dflash2");assert(p.stage(page));
    page.apply("--spec-draft-n-max","3");assert(p.stage(page));
    page.apply("GGML_VK_PRERECORD","1");assert(p.stage(page));
    assert(read(a).find("# keep\r\n# comment\n")!=std::string::npos);
    assert(read(a).find("--custom\nwhatever\n")!=std::string::npos);
    auto trial=boot();auto ui=trial.page();
    assert(ui.number("-c",0)==65536 && ui.point_limit()==16 && ui.value("--spec-type")=="draft-dflash2");
    assert(ui.value("GGML_VK_PRERECORD")=="1" && ui.value("LLAMA_STREAM_ROWS")=="0");
    auto rollback=boot(); assert(read(a)==text && read(e)==env && rollback.commit());
    assert(rollback.stage(page)); auto success=boot(); assert(success.commit());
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
    fs::remove_all(root);
    std::cout<<"V12 controller edits, aliases, conflict protection, rollback and file priority passed\n";
}
