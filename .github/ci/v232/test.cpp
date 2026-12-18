#include "ps5lm-identity232.hpp"
#include "ps5lm-policy232.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <map>
#include <immintrin.h>
#include "hash.h"
struct RankTest {
    int past; uint64_t bytes;
    bool wins(const RankTest &other)const{return past-int((bytes+1048575)/1048576)>other.past;}
};
int main(){
    using namespace identity232;
    namespace fs=std::filesystem;
    std::vector<Part> parts={{"model",1,0},{"ple",2,1},{"ple2",2,2},{"draft",3,0}};
    auto write=[](const std::string&p,char c){std::ofstream(p,std::ios::binary)<<std::string(block*5+17,c);};
    for(auto&p:parts)write(p.path,char('a'+p.role));
    const char *cache="file-check.bin";fs::remove(cache);
    uint64_t key=0;
    auto run=[&](bool full=false,bool pipe=false,int mode=1){
        disk_fast_hasher h;
        auto r=identify(parts,cache,mode,full,h,pipe);
        key=h.checksum();return r;
    };
    auto cold=run();assert(cold.ok && cold.stored && cold.hashed==4);
    auto original=key;
    assert(run().reused==4 && original==key);
    auto overlap=run(true,true);
    assert(overlap.hashed==4 && key==original);
    std::printf("hash_us sequential=%llu pipeline=%llu\n",(unsigned long long)cold.hash_us,(unsigned long long)overlap.hash_us);
    auto t=fs::last_write_time("ple");
    write("ple",'z');fs::last_write_time("ple",t);
    assert(run().reused==4 && key==original);
    assert(run(true).hashed==4 && key!=original);
    original=key;
    assert(run().reused==4 && key==original);
    write("new",'x');fs::last_write_time("new",t);fs::rename("new","ple");
    assert(run().hashed==1 && key!=original);
    fs::last_write_time("draft",t-std::chrono::seconds(10));
    assert(run().hashed==1);
    std::ofstream("model",std::ios::app)<<"!";
    assert(run().hashed==1);
    std::ofstream(std::string(cache)+".tmp")<<"incomplete";
    assert(run().hashed==0);
    std::ofstream(cache)<<"bad";
    assert(run().hashed==4);
    assert(run(false,false,2).hashed==4);
    assert(run().hashed==4);
    const auto draft=parts.back();parts.pop_back();
    assert(run().reused==3);
    parts.push_back(draft);assert(run().hashed==1);
    fs::remove("ple");assert(!run().ok && !fs::exists(cache));
    using namespace policy232;
    reset(42);
    for(int i=0;i<64;i++){
        io.sample(200,io.writes.load(),io.profiles.load());
        Writing w(io.writes,true);io.sample(5000,io.writes.load(),0);
    }
    assert(io.limit && io.busy.p95()==5000 && io.idle.p95()==200);
    assert(io.chunk(false,1<<20)==1<<20 && io.chunk(true,1<<20)==1<<18);
    {Writing w(io.profiles,true);io.sample(777,io.writes.load(),io.profiles.load());}
    assert(io.profile.p95()==777 && io.busy.n==64);
    Candidate disk{ssd,1<<20,0},resident{};
    RankTest r{950,1<<20},b{900,0};
    bool measured=false;
    assert(better(r,disk,b,resident,1000,90,measured) && !measured);
    for(int i=0;i<3;i++){
        prices.note(prefill,100,10000);prices.note(ssd,1<<20,1000);prices.note(park,90,5000);
    }
    assert(!better(r,disk,b,resident,1000,90,measured) && measured);
    assert(better(r,disk,b,resident,1000,0,measured) && measured);
    reset(43);
    assert(better(r,disk,b,resident,1000,90,measured) && !measured);
    std::map<std::string,std::string> h{{"X-PS5LM-Compare",std::string(32,'a')}};
    std::vector<int> x={1,2,3,4,5},y={1,2,3,4,6};
    assert(!synthetic.observe(h,x).ready);
    assert(synthetic.observe(h,y).lcp==4);
    synthetic.observe(h,x);assert(synthetic.observe(h,x).lcp==5);
    synthetic.observe(h,x);x.resize(1);
    auto test=synthetic.observe(h,x);assert(test.lcp==1 && test.a==5 && test.b==1);
}
