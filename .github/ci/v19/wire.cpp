// SPDX-License-Identifier: MIT
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <string>
#include <iterator>

namespace ps5lm { bool send_payload(const char *,int) { std::abort(); } }
extern "C" int ps5lm_prompt_cache_write(int,const char *,const void *,size_t);
extern "C" int ps5lm_prompt_cache_write_ex(int,int,const char *,const void *,size_t);
using namespace ps5lm_ssd;
#include "pins.inc"

int main() {
    const char *slot="slot.bin.part";
    auto write_slot=[&](int op,const std::string &buf=""){
        assert(ps5lm_prompt_cache_write(op,slot,buf.data(),buf.size())==1);
    };
    write_slot(0);
    write_slot(1,"prefix-");
    assert(ps5lm_prompt_cache_write_ex(1,0,"one.part",nullptr,0)==1);
    assert(ps5lm_prompt_cache_write_ex(2,0,"two.part",nullptr,0)==1);
    assert(ps5lm_prompt_cache_write_ex(1,1,"one.part","1",1)==1);
    assert(ps5lm_prompt_cache_write_ex(2,1,"two.part","2",1)==1);
    Writer w;
    auto p=std::make_shared<Point>();
    p->data_tgt.assign(chunk15+21,77);
    p->data_dft={1,2};
    p->data_spec={3,4};
    assert(w.post(*p,"wire.chk"));
    w.finish();
    assert(p->ssd11->state==1);
    auto loaded=w.read<Point>(p);
    assert(loaded && loaded->data_tgt.back()==77 && loaded->data_dft.at(0)==1 && loaded->data_spec.at(1)==4);
    for (auto path:{"deny.chk","short.chk","unconfirmed.chk"}) {
        Point bad;
        bad.data_tgt={1,2,3};
        w.post(bad,path);
        w.finish();
        assert(bad.ssd11 && bad.ssd11->state==-1 && !std::filesystem::exists(path));
        assert(!std::filesystem::exists(std::string(path)+".part"));
    }
    // Cancel a live STOR without completing the file. The temporary
    // file is safe to unlink when close returns, including a delayed 226.
    File16 aborted;
    const char *part="cancel.chk.part";
    assert(aborted.open(part,false) && aborted.remote);
    assert(stream16(&aborted.remote,1,nullptr,"x",1)==1);
    assert(aborted.close(false) && !aborted.remote);
    assert(std::filesystem::file_size(part)==1 && std::remove(part)==0);
    assert(ps5lm_prompt_cache_write_ex(1,2,"one.part",nullptr,0)==1);
    assert(ps5lm_prompt_cache_write_ex(2,2,"two.part",nullptr,0)==1);
    assert(std::filesystem::file_size("one.part")==1 && std::filesystem::file_size("two.part")==1);
    write_slot(1,"suffix");
    write_slot(2);
    std::ifstream f(slot,std::ios::binary);
    assert(std::string(std::istreambuf_iterator<char>(f),{})=="prefix-suffix");
    assert(std::remove(slot)==0);
    assert(w.read<Point>(p));
}
