// SPDX-License-Identifier: MIT
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <unistd.h>
namespace fs=std::filesystem;
using namespace ps5lm_ssd;
struct Snap {
    std::shared_ptr<Ticket> ssd11;
    std::vector<uint8_t> data_tgt,data_dft,data_spec;
    int64_t n_tokens=0;
    int id_task=2,pos_min=0,pos_max=0;
    bool pinned=false;
};
using Index=std::list<std::shared_ptr<const Snap>>;
int main(){
    auto dir=fs::temp_directory_path()/("v11test-"+std::to_string(getpid()));
    assert(fs::create_directory(dir));
    Writer w;
    Index p;
    size_t bytes=0;
    for(int k=1;k<=16;k++){
        w.finish();
        auto cp=std::make_shared<Snap>();
        cp->n_tokens=k*2048;
        cp->pos_min=cp->pos_max=cp->n_tokens-1;
        cp->data_tgt.assign(8192,k);
        cp->data_spec.assign(2,k+3);
        bytes+=8194;
        assert(w.post(*cp,(dir/(std::to_string(k)+".chk")).string()));
        assert(cp->data_tgt.capacity()==0 && cp->data_spec.capacity()==0);
        p.push_back(cp);
    }
    w.finish();
    assert(indexed(p) && w.bytes()==bytes);
    Index parked=p;
    p.clear();
    assert(w.bytes()==bytes);
    // One damaged file cannot poison the rest of the index.
    { std::ofstream out(parked.front()->ssd11->path,std::ios::binary);out<<std::string(8194,'!'); }
    auto one=w.read(parked.back());
    assert(one && one->data_tgt.size()==8192 && one->data_tgt.back()==16 && one->data_spec[0]==19);
    assert(one->pos_min==32767 && !one->ssd11 && parked.back()->data_tgt.empty());
    assert(parked.front()->ssd11->state==1);
    assert(!w.read(parked.front()) && parked.front()->ssd11->state<0);
    parked.pop_front();
    assert(w.bytes()==bytes-8194);
    fs::remove(parked.front()->ssd11->path);
    assert(!w.read(parked.front()));
    parked.pop_front();
    fs::resize_file(parked.front()->ssd11->path,123);
    assert(!w.read(parked.front()));
    parked.clear();
    assert(w.bytes()==0 && fs::is_empty(dir));
    { Snap bad;bad.data_tgt.assign(111,1);w.post(bad,(dir/"missing"/"a").string());w.finish();
      assert(bad.ssd11 && bad.ssd11->state.load()<0); }
    assert(w.bytes()==0);
    for(int stride:{1,2,4,8,16,32,64,128})for(int count:{1,2,4,8,12,16}){
        for(int origin:{0,3,200})for(int len:{2048,8192,48000,98304,131072}){
            int tail=origin+((len-origin-4)/stride)*stride;
            int first=origin+((len/2-origin)/stride)*stride;
            for(bool resume:{true,false}){
                const auto grid=plan(first,tail,2048,stride,origin,count,resume);
                std::set<int> hits;
                for(int n=origin;n<=tail;++n)if(grid.at(n)){
                    assert(n>origin && (n-origin)%stride==0);
                    hits.insert(n);
                }
                assert(hits.count(tail) && hits.size()<=(size_t)count);
                if(count>=2 && resume)assert(hits.count(first));
                if(count==16 && len==98304 && !resume)assert(hits.size()==16);
            }
        }
    }
    for(int i=1;i<=80;i++){
        auto item=std::make_shared<Snap>();item->n_tokens=i*2048;p.push_back(item);
        trim(p,16,32772);assert(p.size()<=16);
        if(i>=16)assert(std::any_of(p.begin(),p.end(),[](auto cp){return cp->n_tokens==32768;}));
        assert(p.back()->n_tokens==i*2048);
    }
    p.clear();
    for(int i=1;i<=80;i++){
        auto item=std::make_shared<Snap>();item->n_tokens=i*2048;p.push_back(item);
        trim(p,4,32772,4096);
        if(i>=2)assert(std::any_of(p.begin(),p.end(),[](auto cp){return cp->n_tokens==4096;}));
        if(i>=16)assert(std::any_of(p.begin(),p.end(),[](auto cp){return cp->n_tokens==32768;}));
        assert(p.back()->n_tokens==i*2048);
    }
    assert(fits(7,3,10) && !fits(7,4,10) && !fits(SIZE_MAX,1,SIZE_MAX));
    assert(fits(1024,1024,0));
    fs::remove(dir);
    std::cout<<"SSD: shared lifetime, on-demand read, corruption, write failure, aligned pins and retention OK\n";
}
