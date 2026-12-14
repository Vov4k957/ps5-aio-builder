// SPDX-License-Identifier: MIT
// Exercise DFlash's actual input graph and APR row upload on an in-memory GGUF.
// Only the backend tensor storage and byte range reader are stand-ins.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>
#include <deque>
using llama_token=int32_t;
enum { GGML_TYPE_I32=0, TEST_QUANT=1 };
struct ggml_tensor {
    int type;
    int64_t ne[2];
    ggml_tensor *view_src=nullptr;
    const void *buffer=nullptr;
    std::vector<uint8_t> bytes;
};
using ggml_context=std::deque<ggml_tensor>;
static ggml_tensor * ggml_new_tensor_2d(ggml_context *c,int type,int64_t w,int64_t h) {
    c->push_back({type,{w,h}});return &c->back();
}
static ggml_tensor * ggml_new_tensor_1d(ggml_context *c,int type,int64_t w) {
    return ggml_new_tensor_2d(c,type,w,1);
}
static void ggml_set_input(ggml_tensor *t){t->buffer=t;}
static void ggml_set_name(ggml_tensor *,const char *){}
static size_t ggml_element_size(const ggml_tensor *){return sizeof(int32_t);}
static size_t ggml_row_size(int type,int64_t w){assert(type==TEST_QUANT && w==2048);return 1152;}
static void ggml_backend_tensor_set(ggml_tensor *t,const void *p,size_t pos,size_t n) {
    assert(t && t->buffer && !pos);t->bytes.resize(n);std::memcpy(t->bytes.data(),p,n);
}
static ggml_tensor *indices=nullptr;
static ggml_tensor *ggml_get_rows(ggml_context *,ggml_tensor *table,ggml_tensor *idx){
    indices=idx;return table;
}
struct llama_read_req{uint16_t file;uint64_t offs;size_t size;void *dst;};
struct llama_model {
    ggml_tensor *tok_embd;
    bool streamed;
    bool stream_src(const ggml_tensor *t,uint16_t &f,uint64_t &o)const {
        if(!streamed || t!=tok_embd)return false;
        f=1;o=(1ULL<<34)+32;return true;
    }
    void read_ranges(const llama_read_req *reqs,size_t n)const {
        assert(streamed && tok_embd);
        for(size_t i=0;i<n;i++){
            auto &r=reqs[i];
            assert(r.file==1 && r.size==1152);
            auto at=r.offs-((1ULL<<34)+32);
            assert(at%1152==0 && at/1152<uint64_t(tok_embd->ne[1]));
            std::memset(r.dst,int(at/1152)%251,r.size);
        }
    }
};
struct llama_ubatch {llama_token *token;int64_t n_tokens;bool is_mixed()const{return false;}};
struct llm_graph_input_embd {
    explicit llm_graph_input_embd(int64_t){}
    ggml_tensor *tokens=nullptr,*table_rows=nullptr,*table_rows_idx=nullptr;
    const ggml_tensor *tok_embd_src=nullptr;
    const llama_model *model=nullptr;
    std::vector<uint8_t> table_data;
    void set_input(const llama_ubatch *ubatch);
};
struct result {
    ggml_tensor *t_inp_tokens=nullptr;
    std::unique_ptr<llm_graph_input_embd> inp;
    void add_input(std::unique_ptr<llm_graph_input_embd> p){inp=std::move(p);}
};
static const llama_model *llama_get_model(const llama_model *p){return p;}
struct llama_model_dflash {
    struct graph_base {
        ggml_context *ctx0;
        const llama_model &model;
        struct {const llama_model *ctx_other;} cparams;
        result *res;
        int64_t n_tokens,n_embd=2048;
        ggml_tensor *streamed_noise_embd=nullptr;
        ggml_tensor *get_tok_embd(graph_base &g,const llama_model &m) {
            return m.tok_embd?m.tok_embd:g.cparams.ctx_other->tok_embd;
        }
        ggml_tensor *build_inp_tokens();
        ggml_tensor *lookup(ggml_tensor *inp_tokens);
    };
};
#define LLAMA_LOG_INFO(...) std::printf(__VA_ARGS__)
#include "rows.inc"

int main(){
    ggml_tensor table{TEST_QUANT,{2048,248320},nullptr,&table};
    ggml_tensor private_table=table;
    for(int mode:{0,1,2})for(int width:{1,2,4,8}){
        ggml_context c;
        result out;
        llama_model tgt{&table,mode!=1},draft{mode==2?&private_table:nullptr,false};
        llama_model_dflash::graph_base graph{&c,draft,{&tgt},&out,width};
        auto *tokens=graph.build_inp_tokens();
        ggml_tensor *leaf=graph.lookup(tokens);
        assert(tokens==out.t_inp_tokens);
        std::vector<llama_token> ids(width,248077);
        llama_ubatch batch{ids.data(),width};
        for(int anchor:{0,425,98672}){
            ids[0]=anchor;
            out.inp->set_input(&batch);
            assert(tokens->bytes.size()==ids.size()*4 && !std::memcmp(tokens->bytes.data(),ids.data(),ids.size()*4));
            if(mode!=0){
                assert(leaf==(mode==2?&private_table:&table) && indices==tokens && !out.inp->table_rows);
                continue;
            }
            assert(leaf!=&table && out.inp->model==&tgt && leaf==out.inp->table_rows);
            assert(indices!=tokens && indices->bytes.size()==4*ids.size());
            assert(leaf->bytes.size()==1152*ids.size() && leaf->ne[1]==width);
            for(int i=0;i<width;i++){
                int32_t idx=-1;std::memcpy(&idx,&indices->bytes[4*i],4);assert(idx==i);
                assert(leaf->bytes[i*1152]==ids[i]%251 && leaf->bytes[i*1152+1151]==ids[i]%251);
            }
        }
    }
    std::puts("DFlash: streamed Qwen rows, selector anchor, reused graph, resident and own embedding tables passed");
}
