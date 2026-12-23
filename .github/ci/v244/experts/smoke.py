"""Emit standalone checks for the installed 0139 header, without model files."""
from pathlib import Path
import sys

include = Path(sys.argv[1])
block = (include / "ps5lm-block236.h").read_text()
start = block.index("auto dump=[]", block.index("void trace(int il,"))
end = block.index("dump(miss);", start)
program = r'''
#include "ps5lm-expert244.hpp"
#include <cassert>
#include <cstring>
#include <vector>

namespace ps5lm22 {
    std::string text;
    unsigned dropped=0;
    bool fail=false;
    void row(const char *fmt,const char *s){
        assert(!std::strcmp(fmt,"%s"));
        if(fail || !*s)++dropped;
        else text+=s;
    }
}

struct Source { unsigned file; uint64_t offs,step244; };
struct Tensor { int ne[4]; uint64_t nb[3]; };
int main(){
    @DUMP@
    for(int n:{0,1,255,256,257,2048,4096}){
        std::vector<int32_t> v(n,175);
        ps5lm22::text.clear();
        dump(v);
        assert(!ps5lm22::dropped && ps5lm22::text.size()==2u*n);
        for(int i=0;i<n;++i)assert(ps5lm22::text.compare(i*2,2,"af")==0);
    }
    ps5lm22::fail=true;
    dump(std::vector<int32_t>(256,1));
    assert(ps5lm22::dropped==1);
    using namespace expert244;
    enabled=true;
    attached.store(true);
    apr_ready.store(true);
    assert(!ready());
    uint64_t position=4096;
    for(unsigned layer=0;layer<40;++layer){
        Source src[3]{};
        for(unsigned p=0;p<3;++p){
            Tensor t{{p==2?512:2048,p==2?2048:512,256,1},{0,0,width(layer,p)}};
            src[p].offs=original[layer][p];
            map(layer,p,src[p],&t);
            assert(src[p].file==2);
            bool rejected=false;
            try { map(layer,p,src[p],&t); }
            catch(const std::runtime_error &) { rejected=true; }
            assert(rejected);
        }
        for(unsigned e=0;e<256;++e)for(unsigned p=0;p<3;++p){
            assert(src[p].offs+e*src[p].step244==position);
            position+=1024*(p==2?(layer<24?392:440):(layer<32?328:392));
        }
    }
    assert(position==11458842624ULL && ready());
    apr_ready.store(false);
    assert(!ready());
}
'''
with Path("smoke.cpp").open("x") as f:
    f.write(program.replace("@DUMP@", block[start:end]))
