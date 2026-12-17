// SPDX-License-Identifier: MIT
#include "server-disk-io.h"
#include "ps5lm-v18.hpp"
#include "ps5lm-roles.hpp"
#include "settings.hpp"
#include <nlohmann/json.hpp>
#include "package.hpp"
#include <cassert>
#include <fstream>
#include <iostream>
#include <filesystem>
#include <deque>
#include <mutex>
#include <condition_variable>
using namespace ps5lm18;
namespace fs=std::filesystem;
using ps5lm17::Role;
struct server_task { int id, id_slot; Role role17; };
static bool independent17(const server_task &) {return true;}
struct server_queue {
    std::mutex mutex_tasks;
    std::condition_variable condition_tasks;
    std::deque<server_task> queue_tasks, queue_tasks_deferred;
    int64_t time_last_task=0;
    void pop_deferred_task(int id_slot);
};
#define QUE_DBG(...)
#define ggml_time_ms() 100
#include "promote.inc"
#undef ggml_time_ms

static void disk(bool idle) {
    const std::string path=idle?"idle":"switch";
    std::vector<unsigned char> buf(1048607);
    for (size_t i=0;i<buf.size();i++) buf[i]=(i*53+7)%251;
    auto write=[&](std::string suffix,bool interrupt) {
        async_disk_stream_writer w(65536,2,0);
        bool cancel=false;
        if (idle || interrupt) w.set_abort_check([&]{return cancel;});
        assert(w.open(path+suffix));
        assert(w.write(buf.data(),123));
        if (interrupt) {
            cancel=true;
            w.abort();
            assert(!fs::exists(path+suffix+".part"));
            return uint64_t(0);
        }
        assert(w.write(buf.data()+123,buf.size()-123));
        assert(w.finish());
        return w.checksum();
    };
    auto read=[&](std::string suffix,uint64_t digest){
        disk_stream_reader r(32768);
        return verify(r,(path+suffix).c_str(),buf.size(),digest);
    };
    auto main=write(".seq",false);
    buf[0]^=1;
    auto draft=write(".dft.seq",false);
    assert(main!=draft);
    for(int repeat=0;repeat<2;++repeat) {
        assert(read(".seq",main) && read(".dft.seq",draft));
        assert(!read(".dft.seq",main));
    }
    // Cancel a replacement while the old pair remains published.
    assert(!write(".seq",true));
    assert(read(".seq",main));
    uint64_t old=14695981039346656037ull;
    for(auto c:buf) old=(old^c)*1099511628211ull;
    assert(!read(".dft.seq",old));
    {std::fstream file(path+".dft.seq",std::ios::in|std::ios::out|std::ios::binary);file.put(42);}
    assert(!read(".dft.seq",draft));
    fs::resize_file(path+".seq",1024);
    assert(!read(".seq",main));
    fs::remove(path+".seq");
    assert(!read(".seq",main));
    fs::remove(path+".dft.seq");
}
int main() {
    assert(sys_tag(1)!=sys_tag(2) && sys_tag(1)!=2 && sys_tag(2)!=2);
    assert(keep_live(true,2048) && !keep_live(true,0) && !keep_live(false,2048));
    assert(!expired(0,28000000) && !expired(1,27000000) && expired(1,27000001));
    for (int n:{1,2047,2048,2049,12830,98304}) {
        int lo=std::max(0,n-2048);
        assert(pair_shape(n,n-1,lo,n-1,2048));
        assert(!pair_shape(n,n-2,lo,n-1,2048));
        assert(!pair_shape(n,n-1,lo,n-2,2048));
        assert(!pair_shape(n,n-1,lo+2,n-1,2048));
    }
    assert(route(true,true,true,2048,true,true)==Park::full_pair);
    assert(route(true,true,true,2048,true,false)==Park::incomplete);
    assert(permanent(route(true,true,false,2048,true,true)));
    assert(permanent(route(true,true,true,2048,false,true)));
    assert(!permanent(Park::incomplete) && permanent(Park::too_large));
    assert(route(true,false,false,0,true,true)==Park::ordinary);
    server_queue q;
    q.queue_tasks_deferred={{1,-1,Role::recall},{2,-1,Role::extract},{3,-1,Role::generation}};
    q.queue_tasks={{4,-1,Role::chat}};
    for(int id:{1,2,3}) {
        q.pop_deferred_task(0);
        assert(!q.queue_tasks.empty());
        if(id==2){assert(q.queue_tasks.front().id==4);q.queue_tasks.pop_front();}
        assert(q.queue_tasks.front().id==id);q.queue_tasks.pop_front();
    }
    assert(q.queue_tasks.empty() && q.queue_tasks_deferred.empty());
    disk(false);disk(true);
    auto m=profile11::factory_menu();
    assert(profile11::valid_menu(m));
    ps5lm::ModelInfo model;
    model.ok=true;model.n_head_kv=4;model.key_length=128;model.value_length=128;model.n_layer=40;
    m["-ngl"]="999";m["-b"]="auto";m["--cache-disk"]="/data/PS5LM/disk-cache/";
    for (std::string k:{"q4_0","q8_0","f16"}) for (std::string v:{"q4_0","q8_0","f16"})
    for (auto ctx:{16384,98304,262144}) for (auto ub:{32,64,128,256,512})
    for (std::string fa:{"off","auto","on"}) for (std::string np:{"1","2","4"}) {
        m["-fa"]=fa;m["-ctk"]=k;m["-ctv"]=v;m["-np"]=np;m["-c"]=std::to_string(ctx);m["-ub"]=std::to_string(ub);
        const bool ok=(fa!="off"||v=="f16")&&np=="1";
        assert(ok==profile11::valid_menu(m));
        const auto args=profile11::server_args(m,"/data/PS5LM");
        assert(args.empty()!=ok);
        if(!ok)continue;
        const bool need=fa!="off" && ((k=="f16" && v=="f16" && ub>=256) || (k!="f16" && v!="f16" && ub>=64));
        assert(package10::scratch18(model,profile11::Page{m,{}})==(need?uint64_t(ctx)*2048:0));
    }
    profile11::Profile p;
    p.open(".");
    assert(p.commit());
    auto bad=p.page();
    bad.apply("-fa","off");bad.apply("-ctv","q4_0");
    assert(!p.stage(bad) && profile11::conflict18(bad));
    auto good=profile11::factory_menu();
    auto invalid=good;
    invalid["-fa"]="off";invalid["-ctv"]="q4_0";
    for(bool pending:{false,true}){
        nlohmann::json j={{"version",1},{"confirmed",pending?good:invalid}};
        if(pending)j["pending"]=invalid;
        std::ofstream("menu-state.json")<<j.dump();
        profile11::Profile next;
        next.open(".");
        assert(next.recovered && next.reason18 && next.active==good && !next.trial);
    }
    fs::remove("menu-state.json");
    std::cout<<"V18: pair, abort, damaged data, FNV mismatch, priority, deadlines and 1215 profiles passed\n";
}
