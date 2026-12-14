#include "package.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <cstdio>

namespace fs = std::filesystem;
using package10::Args;
using package10::discover;
using package10::resolve;
template<class T> std::string raw(T n) { return std::string((const char *)&n,sizeof(n)); }
std::string str(const std::string & s) { return raw<uint64_t>(s.size()) + s; }
void fixture(const std::string & file, const std::string & type, int no=0, int count=1) {
    std::string arch = type=="mmproj" ? "clip" : "arbitrary";
    auto data = str("general.architecture")+raw<uint32_t>(8)+str(arch)
        +str("general.type")+raw<uint32_t>(8)+str(type)
        +str(arch+".block_count")+raw<uint32_t>(4)+raw<uint32_t>(32)
        +str(arch+".embedding_length")+raw<uint32_t>(4)+raw<uint32_t>(1024)
        +str("split.no")+raw<uint32_t>(2)+raw<uint16_t>(no)
        +str("split.count")+raw<uint32_t>(2)+raw<uint16_t>(count);
    std::ofstream(file,std::ios::binary) << "GGUF" << raw<uint32_t>(3) << raw<uint64_t>(0) << raw<uint64_t>(6) << data;
}
int main() {
    char tmp[]="/tmp/ps5lm-v10-XXXXXX";
    assert(mkdtemp(tmp));
    const std::string dir = tmp;
    const auto model=dir+"/renamed part-of-my-model.GGUF", second=dir+"/a.gguf", vision=dir+"/eyes.gguf";
    assert(!discover(dir).error.empty());
    fixture(vision,"mmproj");
    fixture(dir+"/artist.gguf","adapter");
    std::ofstream(dir+"/broken.gguf") << "bad";
    assert(!discover(dir).error.empty());
    fixture(model,"model");
    auto p=discover(dir);
    assert(p.error.empty() && p.model.path==model && p.model.mmproj==vision && p.parts.size()==1);
    const Args profile = {"-m","/data/PS5LM/models/old.gguf","--model=stale","-c","98304","--mmproj","/data/PS5LM/models/a.gguf"};
    assert(resolve(profile,p.model)==Args({"-m",model,"-c","98304","--mmproj",vision}));
    assert(resolve({"-c","65536"},p.model)==Args({"-m",model,"-c","65536"}));
    assert(resolve({"--model","old","--no-mmproj"},p.model)==Args({"-m",model,"--no-mmproj"}));
    assert(resolve({"-m","--port","8081"},p.model)==Args({"-m",model,"--port","8081"}));
    fixture(second,"model");
    assert(!discover(dir).error.empty());
    fs::remove(second);
    fixture(model,"model",0,2);
    assert(!discover(dir).error.empty());
    fixture(second,"model",1,2);
    p=discover(dir);
    assert(p.error.empty() && p.parts==Args({model,second}));
    assert(p.model.file_bytes==fs::file_size(model)+fs::file_size(second));
    assert(package10::publish_parts(p) && std::getenv("PS5LM_PKG_PART_1")==second);
    fixture(dir+"/duplicate.gguf","model",1,2);
    assert(!discover(dir).error.empty());
    fs::remove_all(dir);
    puts("Package discovery, renamed splits, auxiliary GGUFs and stale settings passed");
}
