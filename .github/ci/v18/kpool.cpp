// Exercise the production inc_hit input cache with overwritten and relocated graph storage.
#include <cstdint>
#include <cstring>
#include <vector>
#include <cassert>
#include <iostream>
using llama_seq_id=int;
using ggml_fp16_t=uint16_t;
enum ggml_type { GGML_TYPE_F16,GGML_TYPE_F32,GGML_TYPE_COUNT };
struct Layout {
    uint64_t epoch=1;
    #include "shadow.inc"
};
int main(){
    for (auto type:{GGML_TYPE_F16,GGML_TYPE_F32}) {
        Layout lay;
        constexpr uint32_t kpool=4,n_pool=8,n_pool_real=6,n_kv=55,sq_n_pool=6,nv=6;
        int32_t cells[n_pool],idx[kpool*n_pool];
        alignas(float) unsigned char mask[4*n_pool],other[4*n_pool];
        int32_t *pcell=cells,*pidx=idx;
        for(int i=0;i<8;++i) cells[i]=i*12+3;
        for(int i=0;i<32;++i) idx[i]=i*13+7;
        const size_t bytes=type==GGML_TYPE_F16 ? 16 : 32;
        for(unsigned i=0;i<bytes;i++)mask[i]=i+11;
        struct {ggml_type type;void *data;} m{type,mask};
        auto pool_mask=&m;
        struct { uint32_t n_pool_real; } st{6};
        struct { int seq_id[1][1]; } u{{{0}}};
        auto ubatch=&u;
        int s=0;
        #include "store.inc"
        auto hit=[&]{
            #include "guard.inc"
                #include "copy.inc"
                return true;
            }
            return false;
        };
        for (int pass=0;pass<2;pass++){
            m.data=pass?other:mask;
            memset(cells,0,sizeof cells);memset(idx,0,sizeof idx);memset(m.data,0,bytes);
            assert(hit());
            for(int i=0;i<8;++i)assert(cells[i]==i*12+3);
            for(int i=0;i<32;++i)assert(idx[i]==i*13+7);
            for(unsigned i=0;i<bytes;i++)assert(((unsigned char *)m.data)[i]==i+11);
        }
        ++lay.epoch;assert(!hit());--lay.epoch;
        s=1;assert(!hit());s=0;
        m.type=GGML_TYPE_COUNT;assert(!hit());m.type=type;
        lay.inc_valid=false;assert(!hit());
    }
    std::cout<<"kpool: restored inputs after buffer reuse, invalidation, F16 and F32 passed\n";
}
