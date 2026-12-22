// SPDX-License-Identifier: GPL-3.0-or-later
// PS5LM v24.4 A. Qwen4 b8 draft, batch of one sequence. No mutable target alias.
#pragma once
#include "ggml-alloc.h"
#include "ggml-backend.h"
#include "gguf.h"
#include "llama-memory-hybrid-idx.h"
#include "llama-memory-recurrent.h"
#include "llama-kv-cache.h"
#include "llama-model.h"
#include "ps5lm-lora1.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <deque>
#include <cstring>
#include <memory>
#include <fstream>
#include <numeric>
#include <stdexcept>
#include <unordered_map>

namespace dsp244 {
using F=std::vector<float>;
using I=std::vector<int32_t>;
using S=std::string;
using T=ggml_tensor;
constexpr int H=2048, V=248320, B=7;
static void need(bool b,const char *why){ if(!b)throw std::runtime_error(why); }
static float dot(const float *x,const float *y,int n){
    float z=0;for(int i=0;i<n;++i)z+=x[i]*y[i];return z;
}
static float sig(float x){return 1.f/(1.f+std::exp(-x));}
static F silu(F x){for(float &v:x)v*=sig(v);return x;}
static F plus(F x,const F &y,float scale=1){
    need(!y.empty()&&x.size()%y.size()==0,"add");
    for(size_t i=0;i<x.size();++i)x[i]+=scale*y[i%y.size()];
    return x;
}
static F times(F x,const F &y){
    need(!y.empty()&&x.size()%y.size()==0,"mul");
    for(size_t i=0;i<x.size();++i)x[i]*=y[i%y.size()];
    return x;
}
static F piece(const F &x,size_t start,size_t n){
    need(start<=x.size()&&n<=x.size()-start,"slice");
    return F(x.begin()+start,x.begin()+start+n);
}
static void append(F &x,const F &y){x.insert(x.end(),y.begin(),y.end());}
static F cat(const F &x,const F &y,int rows=1){
    need(x.size()%rows==0&&y.size()%rows==0,"cat");
    F out;out.reserve(x.size()+y.size());
    for(int i=0;i<rows;++i)for(auto *z:{&x,&y})
        out.insert(out.end(),z->begin()+i*(z->size()/rows),z->begin()+(i+1)*(z->size()/rows));
    return out;
}
static F rms(F x,const F &w){
    const int n=int(w.size());
    need(n&&x.size()%n==0,"norm");
    for(size_t j=0;j<x.size();j+=n){
        float *v=x.data()+j;
        float a=1.f/std::sqrt(dot(v,v,n)/n+1.e-6f);
        for(int i=0;i<n;++i)v[i]*=w[i]*a;
    }
    return x;
}
static void soft(float *v,int n){
    float m=*std::max_element(v,v+n),d=0;
    for(int i=0;i<n;++i)d+=(v[i]=std::exp(v[i]-m));
    need(d>0&&std::isfinite(d),"softmax");
    for(int i=0;i<n;++i)v[i]/=d;
}
static I best(const float *a,int n,int k){
    need(k>0&&n>=k,"shortlist");
    I ix(n);std::iota(ix.begin(),ix.end(),0);
    for(int i=0;i<n;++i)need(!std::isnan(a[i]),"nan score");
    std::partial_sort(ix.begin(),ix.begin()+k,ix.end(),[&](int i,int j){
        return a[i]==a[j]?i<j:a[i]>a[j];});
    ix.resize(k);return ix;
}
static F causal(const F &q,const F &k,const F &v,int heads,int dims){
    const int n=int(k.size())/dims,r=int(q.size())/dims,d=dims/heads;
    need(r<=n&&n<=B&&k.size()==v.size(),"causal");
    F out(q.size());
    for(int t=0;t<r;++t)for(int h=0;h<heads;++h){
        float a[B];int s=n-r+t,off=h*d;
        for(int j=0;j<=s;++j)a[j]=dot(&q[t*dims+off],&k[j*dims+off],d)/std::sqrt(float(d))
            -.25f*std::exp2(float(h)/(heads-1))*(s-j);
        soft(a,s+1);
        for(int j=0;j<=s;++j)for(int u=0;u<d;++u)out[t*dims+off+u]+=a[j]*v[j*dims+off+u];
    }
    return out;
}
struct Row {
    int pos=-1;
    F taps[7],head,score[5];
    std::shared_ptr<const I> pools;
};
using Buffer=std::unique_ptr<ggml_backend_buffer,decltype(&ggml_backend_buffer_free)>;
using Ctx=std::unique_ptr<ggml_context,decltype(&ggml_free)>;
struct Engine {
    llama_context *target;
    const llama_model &model;
    ggml_backend_t gpu=nullptr;
    Ctx weights{nullptr,ggml_free};
    Buffer data{nullptr,ggml_backend_buffer_free},work{nullptr,ggml_backend_buffer_free};
    std::unordered_map<S,T*> matrices;
    std::unordered_map<S,F> vec;
    std::unordered_map<S,I> ids;
    std::deque<Row> history;
    int pending=-1;
    unsigned rounds=0,skips=0,prefill_logs=0;
    bool disabled=false;
    const F &w(const S &s)const{return vec.at(s);}
    explicit Engine(llama_context *t,const char *path):target(t),model(t->get_model()){
        need(llama_model_is_qwen4_35b_a3b(&model)&&model.output&&model.tok_embd&&!model.output_s,"target");
        for(T *m:{model.output,model.tok_embd})
            need(m->ne[0]==H&&m->ne[1]==V&&m->buffer,"target vocab");
        auto sched=t->get_sched();
        need(sched,"no target scheduler");
        // PS5 is an APU. Match the device classes used by the title, but keep
        // the first compatible dedicated GPU ahead of an integrated one.
        auto output_type=ggml_backend_buffer_get_type(model.output->buffer);
        auto embed_type=ggml_backend_buffer_get_type(model.tok_embd->buffer);
        need(output_type&&embed_type,"target buffer type");
        const bool embed_host=ggml_backend_buffer_is_host(model.tok_embd->buffer);
        const int count=ggml_backend_sched_get_n_backends(sched);
        LLAMA_LOG_INFO("DSpine2 target backends=%d output=%s embedding=%s embedding_host=%d\n",
            count,ggml_backend_buft_name(output_type),ggml_backend_buft_name(embed_type),int(embed_host));
        int best=0;
        bool found_gpu=false,found_output=false;
        for(int i=0;i<count;++i){
            auto b=ggml_backend_sched_get_backend(sched,i);
            auto dev=b?ggml_backend_get_device(b):nullptr;
            if(!dev){
                LLAMA_LOG_INFO("DSpine2 backend[%d] missing device\n",i);
                continue;
            }
            const auto type=ggml_backend_dev_type(dev);
            const bool discrete=type==GGML_BACKEND_DEVICE_TYPE_GPU;
            const bool integrated=type==GGML_BACKEND_DEVICE_TYPE_IGPU;
            auto default_type=ggml_backend_get_default_buffer_type(b);
            const bool output_ok=ggml_backend_supports_buft(b,output_type);
            const bool embed_ok=ggml_backend_supports_buft(b,embed_type);
            LLAMA_LOG_INFO("DSpine2 backend[%d]=%s type=%s(%d) default=%s output_ok=%d embedding_ok=%d\n",
                i,ggml_backend_name(b),discrete?"GPU":integrated?"IGPU":"other",int(type),
                default_type?ggml_backend_buft_name(default_type):"none",int(output_ok),int(embed_ok));
            if((!discrete&&!integrated)||!default_type)continue;
            found_gpu=true;
            if(!output_ok)continue; // mm() always projects through the target output on this backend.
            found_output=true;
            if(!embed_host&&!embed_ok)continue; // rows() also supports host-resident embeddings.
            const int rank=discrete?2:1;
            if(rank>best){gpu=b;best=rank;}
        }
        need(found_gpu,"target GPU or IGPU with default buffer missing");
        need(found_output,"target output buffer unsupported");
        need(gpu,"target embedding buffer unsupported");
        LLAMA_LOG_INFO("DSpine2 selected backend=%s\n",ggml_backend_name(gpu));
        need(model.hparams.indexer_kpool>0&&model.hparams.indexer_head_size>0,"target has no QSA index");
        ggml_context *ctx=nullptr;
        std::unique_ptr<gguf_context,decltype(&gguf_free)> gg(gguf_init_from_file(path,{true,&ctx}),gguf_free);
        weights.reset(ctx);
        auto *g=gg.get();
        struct Item {const char *key;int cols,rows;ggml_type type;};
        static const Item layout[]={
#include "dsp244-layout.inc"
        };
        need(g&&ctx&&gguf_get_n_tensors(g)==244&&sizeof(layout)/sizeof(*layout)==244,"inventory");
        for(const auto &it:layout){
            auto *x=ggml_get_tensor(ctx,it.key);
            need(x&&x->type==it.type&&x->ne[0]==it.cols&&x->ne[1]==it.rows&&
                 x->ne[2]==1&&x->ne[3]==1&&ggml_is_contiguous(x),"shape");
            matrices.emplace(it.key,x);
        }
        const auto size=ggml_backend_alloc_ctx_tensors_from_buft_size(ctx,ggml_backend_get_default_buffer_type(gpu));
        need(size&&size<=(660u<<20),"weight budget");
        size_t available=0,total=0;
        ggml_backend_dev_memory(ggml_backend_get_device(gpu),&available,&total);
        // Some UMA drivers cannot report free device memory. The actual allocations
        // below remain checked independently of the S24 host budget.
        if(total&&available)need(available>size+(480u<<20),"draft memory reserve");
        work.reset(ggml_backend_alloc_buffer(gpu,12u<<20));
        need(bool(work),"workspace");
        data.reset(ggml_backend_alloc_ctx_tensors(ctx,gpu));
        need(bool(data),"weight allocation");
        ggml_backend_buffer_set_usage(data.get(),GGML_BACKEND_BUFFER_USAGE_WEIGHTS);
        std::ifstream f(path,std::ios::binary|std::ios::ate);
        auto length=f.tellg();
        need(f.good()&&length>0&&length<=std::streamoff(660u<<20),"draft size");
        std::vector<char> tmp(2u<<20);
        for(const auto &it:layout){
            auto *x=matrices.at(it.key);
            const auto off=gguf_get_data_offset(g)+gguf_get_tensor_offset(g,gguf_find_tensor(g,it.key));
            const size_t bytes=ggml_nbytes(x);
            need(off<=size_t(length)&&bytes<=size_t(length)-off,"draft range");
            f.seekg(off);
            for(size_t i=0;i<bytes;){
                size_t n=std::min(tmp.size(),bytes-i);
                need(bool(f.read(tmp.data(),n)),"draft read");
                ggml_backend_tensor_set(x,tmp.data(),i,n);
                i+=n;
            }
            if(x->type==GGML_TYPE_I32){
                I &a=ids[it.key];a.resize(bytes/4);ggml_backend_tensor_get(x,a.data(),0,bytes);
            }else if(x->type==GGML_TYPE_F32 && bytes<=(1u<<20)){
                F &a=vec[it.key];a.resize(bytes/4);ggml_backend_tensor_get(x,a.data(),0,bytes);
                for(float v:a)need(std::isfinite(v),"nonfinite weights");
            }
        }
        for(int x:ids.at("bridge.core_ids"))need(x>=0&&x<V,"core id");
        const auto &tokens=ids.at("bridge.cluster_token_ids"),&mask=ids.at("bridge.cluster_is_novel");
        for(size_t i=0;i<tokens.size();++i)if(mask[i])need(tokens[i]>=0&&tokens[i]<V,"cluster id");
    }
    // Only ephemeral inputs and outputs use work. The target scheduler is not reset.
    F op(T *m,int n,const void *in,bool gather){
        need(m&&m->buffer&&m->data&&n>0&&ggml_backend_supports_buft(gpu,ggml_backend_buffer_get_type(m->buffer)),"device");
        Ctx c(ggml_init({128u<<10,nullptr,true}),ggml_free);
        need(bool(c),"graph allocation");
        T *x=gather?ggml_new_tensor_1d(c.get(),GGML_TYPE_I32,n):ggml_new_tensor_2d(c.get(),GGML_TYPE_F32,m->ne[0],n);
        // K/V stream views can carry a VIEW op. Only reference their existing
        // allocation, never schedule the original graph in this temporary one.
        T leaf=*m;
        leaf.op=GGML_OP_NONE;
        for(auto &src:leaf.src)src=nullptr;
        T *y=gather?ggml_get_rows(c.get(),&leaf,x):ggml_mul_mat(c.get(),&leaf,x);
        need(y->type==GGML_TYPE_F32&&ggml_backend_supports_op(gpu,y),"unsupported op");
        auto *graph=ggml_new_graph_custom(c.get(),16,false);
        ggml_build_forward_expand(graph,y);
        auto *buf=work.get();ggml_backend_buffer_reset(buf);
        size_t at=0,align=ggml_backend_buffer_get_alignment(buf);
        for(T *a:{x,y}){
            at=(at+align-1)/align*align;
            need(at+ggml_backend_buffer_get_alloc_size(buf,a)<=ggml_backend_buffer_get_size(buf),"op too large");
            auto addr=static_cast<char *>(ggml_backend_buffer_get_base(buf))+at;
            need(ggml_backend_tensor_alloc(buf,a,addr)==GGML_STATUS_SUCCESS,"tensor allocation");
            at+=ggml_backend_buffer_get_alloc_size(buf,a);
        }
        ggml_backend_tensor_set(x,in,0,ggml_nbytes(x));
        need(ggml_backend_graph_compute(gpu,graph)==GGML_STATUS_SUCCESS,"compute");
        F result(ggml_nelements(y));
        ggml_backend_tensor_get(y,result.data(),0,ggml_nbytes(y));
        return result;
    }
    F mm(T *m,const F &x){
        need(!x.empty()&&x.size()%m->ne[0]==0,"projection");
        return op(m,int(x.size()/m->ne[0]),x.data(),false);
    }
    F lin(const S &key,const F &x){return mm(matrices.at(key+".weight"),x);}
    F rows(T *m,const I &index){
        need(m&&m->data&&m->buffer&&m->ne[2]==1&&m->ne[3]==1,"gather storage");
        for(int id:index)need(id>=0&&id<m->ne[1],"gather id");
        int d=int(m->ne[0]);F y;y.reserve(index.size()*d);
        if(ggml_backend_buffer_is_host(m->buffer)){
            auto traits=ggml_get_type_traits(m->type);
            std::vector<char> raw(ggml_row_size(m->type,d));
            for(int j:index){
                size_t a=y.size();y.resize(a+d);
                ggml_backend_tensor_get(m,raw.data(),j*m->nb[1],raw.size());
                if(m->type==GGML_TYPE_F32)std::memcpy(y.data()+a,raw.data(),d*4);
                else {need(traits&&traits->to_float,"row storage");traits->to_float(raw.data(),y.data()+a,d);}
            }
        }else{
            for(size_t i=0;i<index.size();i+=1024)
                append(y,op(m,int(std::min<size_t>(1024,index.size()-i)),index.data()+i,true));
        }
        return y;
    }
    // The same position can be evaluated again after rejection or a prompt edit.
    // Keep at most two preceding convolution inputs plus one verification block.
    void reset(){history.clear();pending=-1;}
    void prune(int next){while(!history.empty()&&history.back().pos>=next)history.pop_back();}
    void commit(int kept){
        if(pending>=0)prune(pending+1+kept);
        pending=-1;
    }
    static F read(T *x,int i,int width){
        need(x&&x->data&&x->type==GGML_TYPE_F32&&x->ne[0]==width&&i>=0&&
             i<x->ne[1]&&x->nb[0]==sizeof(float),"capture layout");
        F r(width);ggml_backend_tensor_get(x,r.data(),i*x->nb[1],4*width);
        return r;
    }
    void capture(const llama_ubatch &u,const llm_graph_result *res){
        if(disabled)return;
        try{
            need(res&&u.pos&&u.n_tokens&&u.n_seqs_unq==1&&u.token,"non-text batch");
            ggml_backend_sched_synchronize(target->get_sched());
            auto *pool=res->dsp_pool;
            auto map=std::make_shared<I>();
            if(pool&&pool->data&&pool->type==GGML_TYPE_I32&&ggml_is_contiguous(pool)){
                need(ggml_nelements(pool)<=262144,"pool size");
                map->resize(ggml_nelements(pool));
                ggml_backend_tensor_get(pool,map->data(),0,4*map->size());
            }
            int n=int(u.n_tokens),out=0;
            const int start=std::max(0,n-10);
            // Only the two GDN taps are consumed from preceding rows. For a
            // large prefill, read each contiguous GDN tail in a single transfer.
            F tail[2];
            int transfers=0;
            const auto before=n>10&&prefill_logs<3?ggml_time_us():0;
            if(n>10)for(int j=0;j<2;++j){
                auto *x=res->dsp_mix[5+j];
                if(!x||!x->data||x->type!=GGML_TYPE_F32||x->ne[0]!=H||x->ne[1]<n||
                   x->nb[0]!=sizeof(float)||x->nb[1]!=H*sizeof(float))continue;
                tail[j].resize((n-start)*H);
                ggml_backend_tensor_get(x,tail[j].data(),start*x->nb[1],tail[j].size()*sizeof(float));
                ++transfers;
            }
            if(n>10){history.clear();}
            for(int i=0;i<n;++i){
                bool output=u.output&&u.output[i];
                int k=out;out+=output;
                if(i<start)continue;
                need(u.n_seq_id[i]==1&&u.seq_id[i][0]==0,"sequence");
                Row r;r.pos=u.pos[i];
                prune(r.pos);
                if(!history.empty()&&history.back().pos+1!=r.pos)history.clear();
                // draft() checks head before using taps 0..4. A row without
                // output can only supply a GDN boundary, including on rollback.
                for(int j=output?0:5;j<7;++j){
                    if(j>=5&&!tail[j-5].empty()){
                        auto begin=tail[j-5].begin()+(i-start)*H;
                        r.taps[j].assign(begin,begin+H);
                    }else{
                        r.taps[j]=read(res->dsp_mix[j],i,H);
                        ++transfers;
                    }
                }
                if(output){
                    auto *head=res->get_embd();
                    r.head=read(head,head&&head->ne[1]==n?i:k,H);
                    if(r.pos>=2048&&pool){
                        r.pools=map;
                        for(int j=0;j<5;++j)if(res->dsp_scores[j])
                            r.score[j]=read(res->dsp_scores[j],i,int(pool->ne[1]));
                    }
                }
                history.emplace_back(std::move(r));if(history.size()>10)history.pop_front();
            }
            if(before){
                ++prefill_logs;
                LLAMA_LOG_INFO("DSpine2 capture n=%d outputs=%d mix_reads=%d capture_us=%lld\n",
                    n,out,transfers,(long long)(ggml_time_us()-before));
            }
        }catch(const std::exception &e){
            if(skips++<3)LLAMA_LOG_WARN("DSpine2 capture: %s\n",e.what());
            reset();
        }
    }
    // Resolve physical cells, including after compaction. Scores are from the
    // actual query at position a-1. Never use unordered top-k output or stale cells.
    I select(llama_kv_cache &cache,int li,int a,int stream){
        const auto &seq=cache.v_cells.at(stream).seq_pos_get(0);
        need(a>0&&int(seq.size())==a&&seq.begin()->first==0&&seq.rbegin()->first==a-1,"non-contiguous prefix");
        const auto &r=history.back();
        I chosen;chosen.reserve(std::min(a,2048));
        const int start= a<=2048 ? 0:a-512;
        if(start){
            auto &score=r.score[li];
            need(r.pools&&!score.empty()&&r.pools->size()%score.size()==0,"no QSA selection");
            int size=int(r.pools->size()/score.size());
            need(size>0&&size<=128,"pool layout");
            auto order=best(score.data(),int(score.size()),std::min<int>(int(score.size()),(2048+size-1)/size));
            for(int b:order){
                if(!std::isfinite(score[b]))continue;
                for(int j=0;j<size&&chosen.size()<1536;++j){
                    int id=r.pools->at(b*size+j);
                    if(id<0||id>=int(cache.v_cells.at(stream).size()))continue;
                    auto &cells=cache.v_cells.at(stream);
                    if(cells.is_empty(id))continue;
                    auto pos=cells.pos_get(id);
                    if(pos>=0&&pos<start&&seq.count({pos,uint32_t(id)}))chosen.push_back(id);
                }
                if(chosen.size()==1536)break;
            }
            need(chosen.size()==1536,"short QSA prefix");
        }
        for(auto p=seq.lower_bound({start,0});p!=seq.end();++p)chosen.push_back(int(p->second));
        need(int(chosen.size())==std::min(a,2048)&&std::set<int>(chosen.begin(),chosen.end()).size()==chosen.size(),"ambiguous QSA");
        return chosen;
    }
    static void unrotate(F &x,T *rot){
        if(!rot)return;
        const int n=int(rot->ne[0]);
        need(n>=1&&n<=256&&!(n&(n-1))&&256%n==0,"rotation");
        for(size_t o=0;o<x.size();o+=n){
            for(int step=1;step<n;step*=2)for(int i=0;i<n;i+=2*step)for(int j=0;j<step;++j){
                auto &lo=x[o+i+j],&hi=x[o+i+j+step];float v=lo;
                lo=v+hi;hi=v-hi;
            }
            const float z=1.f/std::sqrt(float(n));for(int i=0;i<n;++i)x[o+i]*=z;
        }
    }
    void prefix(llama_memory_hybrid &mem,int li,int a,F &key,F &value){
        auto &kv=*mem.get_mem_attn();
        int st=int(kv.seq_to_stream.at(0));
        const auto &layer=kv.layers.at(kv.map_layer_ids.at(23+4*li));
        T *k=layer.k_stream.at(st),*v=layer.v_stream.at(st);
        need(!kv.v_trans&&k&&v&&!layer.k_scale&&!layer.v_scale&&k->ne[0]==512&&v->ne[0]==512&&
             (k->type==GGML_TYPE_Q8_0||k->type==GGML_TYPE_F16)&&
             (v->type==GGML_TYPE_Q4_0||v->type==GGML_TYPE_Q8_0||v->type==GGML_TYPE_F16),"unsupported KV");
        auto sel=select(kv,li,a,st);
        key=rows(k,sel);value=rows(v,sel);
        unrotate(key,layer.k_rot);unrotate(value,layer.v_rot);
    }
    F state(llama_memory_hybrid &mem,int lid,int a){
        auto &r=*mem.get_mem_recr();
        auto tail=r.cells.at(0).tail;
        need(tail>=0,"missing state");
        auto &cell=r.cells.at(tail);
        need(cell.has_seq_id(0)&&cell.pos==a-1,"GDN position");
        uint32_t rollback=r.n_rs_seq?r.rs_idx.at(0):0;
        need(rollback<=r.n_rs_seq&&rollback<=cell.rs_max,"rollback");
        const auto index=rollback*r.size+uint32_t(cell.src>=0?cell.src:tail);
        auto *s=r.s_l.at(lid);
        need(s&&s->ne[0]==32*128*128&&index<s->ne[1]&&(s->type==GGML_TYPE_F32||s->type==GGML_TYPE_F16),"GDN shape");
        if(s->type==GGML_TYPE_F32)return read(s,int(index),int(s->ne[0]));
        return rows(s,{int(index)});
    }
    F conv(const S &p,const F &x,const F &ak,int side){
        auto &base=w(p+".base_kernel");F y(x.size());
        for(int t=0;t<B;++t)for(int j=0;j<H;++j){
            int i=t*H+j,a=t*512+side*256+j/16,b=side*2*H+j;
            y[i]=(base[b]+ak[a])*x[i]+(base[b+H]+ak[a+128])*(t?x[i-H]:0);
        }
        return y;
    }
    void rope(float *x,const F &norm,int pos,const float *scale){
        float f=1.f/std::sqrt(dot(x,x,256)/256+1e-6f);
        for(int i=0;i<256;++i)x[i]*=f*(1+norm[i]);
        for(int i=0;i<32;++i){
            double phase=pos*std::pow(1.e7,-double(i)/32);
            float c=float(std::cos(phase)),s=float(std::sin(phase)),lo=x[i],hi=x[i+32];
            x[i]=lo*c-hi*s;x[i+32]=lo*s+hi*c;
        }
        if(scale)for(int j=0;j<256;++j)x[j]*=1+scale[j];
    }
    F qsa(llama_memory_hybrid &mem,int li,int a,const S &p,const F &x,const F &steer,F &stats){
        F keys,values;prefix(mem,li,a,keys,values);
        const int n=int(keys.size()/512);
        F q=lin(p+"q_proj",plus(x,steer));
        F kv=plus(x,steer,.5f),k=lin(p+"k_proj",kv),v=lin(p+"v_proj",kv);
        for(int t=0;t<B;++t)for(int h=0;h<2;++h)
            rope(&k[512*t+256*h],w(p+"k_norm.weight"),a+t,nullptr);
        append(keys,k);append(values,v);
        F o(B*4096),probs(n+B);stats.resize(B*32);
        for(int t=0;t<B;++t)for(int h=0;h<16;++h){
            auto *z=&q[(t*16+h)*512];
            rope(z,w(p+"q_norm.weight"),a+t,&w(p+"q_scale")[h*256]);
            int end=n+t+1,off=(h/8)*256;
            for(int j=0;j<end;++j)probs[j]=dot(z,&keys[j*512+off],256)/16;
            float peak=*std::max_element(probs.begin(),probs.begin()+end),sum=0;
            for(int j=0;j<end;++j)sum+=(probs[j]=std::exp(probs[j]-peak));
            float lse=peak+std::log(sum),sink=sig(w(p+"sink_logits")[h]-lse);
            stats[t*32+h]=sink;stats[t*32+16+h]=std::tanh(.1f*lse);
            float *out=&o[(t*16+h)*256];
            for(int j=0;j<end;++j){
                float b=probs[j]*(1-sink)/sum;
                for(int u=0;u<256;++u)out[u]+=b*values[j*512+off+u];
            }
            for(int j=0;j<256;++j)out[j]*=sig(z[256+j]);
        }
        F y=lin(p+"o_proj",o);
        return plus(y,lin(p+"o_adapt_up",silu(lin(p+"o_adapt_down",y))));
    }
    // Equivalent serial delta recurrence on private scratch, never the live SSM.
    F gdn(llama_memory_hybrid &mem,int li,int a,const S &layer,const F &x,const F &steer,const F &stats){
        const int lid=li==4?38:34;
        const S p=layer+"gdn_reader.",g=layer+"clsm_gate.";
        F s=state(mem,lid,a),boundary(3*H);
        for(int lag=1;lag<=std::min(a,3);++lag){
            auto &b=history.at(history.size()-lag);
            need(b.pos==a-lag,"GDN boundary");
            const auto &z=b.taps[lid==34?5:6];
            std::copy(z.begin(),z.end(),boundary.begin()+(3-lag)*H);
        }
        auto convolve=[&](const S &key,const F &h,const S &kernel,int width){
            auto all=lin(p+key,cat(boundary,h));
            const F &coeff=w(p+kernel);
            F y(B*width);
            for(int i=0;i<B*width;++i){
                for(int j=0;j<4;++j)y[i]+=coeff[4*(i%width)+j]*all[j*width+i];
            }
            return silu(std::move(y));
        };
        auto normalize=[](float *z){
            float a=1.f/std::sqrt(dot(z,z,128)+1e-6f);
            for(int i=0;i<128;++i)z[i]*=a;
        };
        F q=convolve("q_proj",plus(x,steer),"conv_q_weight",H),kv,alpha,beta;
        if(li>2){
            kv=convolve("kv_proj",x,"conv_kv_weight",6144);
            alpha=plus(lin(p+"in_proj_a",x),w(p+"dt_bias"));
            beta=lin(p+"in_proj_b",x);
        }
        F z=lin(p+"in_proj_z",x),o(B*4096);
        for(int t=0;t<B;++t){
            for(int j=0;j<16;++j){
                normalize(&q[t*H+j*128]);
                if(li>2)normalize(&kv[t*6144+j*128]);
            }
            for(int j=0;j<32;++j){
                const float *query=&q[t*H+(j/2)*128];
                // llama.cpp _LinearAttentionVReorderBase exports [replica,K]
                // while Tencent projects [K,replica]. Only S is in target layout.
                const int state_head=(j%2)*16+j/2;
                int off=t*4096+128*j;
                float decay=1,rate=0;
                if(li>2){
                    float u=alpha[t*32+j];
                    decay=std::exp(-std::exp(w(p+"A_log")[j])*(u>20?u:std::log1p(std::exp(u))));
                    rate=sig(beta[t*32+j]);
                }
                for(int d=0;d<128;++d){
                    auto *row=&s[(state_head*128+d)*128];
                    if(li>2){
                        auto *key=&kv[t*6144+(j/2)*128];
                        float delta=rate*(kv[t*6144+H+j*128+d]-decay*dot(row,key,128));
                        for(int u=0;u<128;++u)row[u]=decay*row[u]+delta*key[u];
                    }
                    o[off+d]=dot(row,query,128)/std::sqrt(128.f);
                }
            }
        }
        for(auto &v:z)v=sig(v);
        auto go=lin(p+"out_proj",times(rms(o,w(p+"norm.weight")),z));
        auto st=plus(lin(g+"s_down",stats),w(g+"s_down.bias"));
        auto gate=lin(g+"gate_up",silu(plus(lin(g+"h_down",x),st)));
        const auto &base=w(g+"base_scale");
        for(size_t i=0;i<gate.size();++i)go[i]*=base[i%H]+.5f*std::tanh(gate[i]);
        return go;
    }
    // Spherical dynamic codebook. Limit each row gather to 1024 tokens.
    F expectation(const F &query,const F &router,float beta,const F &anchor){
        const auto &core=ids.at("bridge.core_ids"),&dyn=ids.at("bridge.cluster_token_ids"),
                   &mask=ids.at("bridge.cluster_is_novel");
        F out=anchor;out.resize(B*H);
        constexpr int N=B-1;
        std::array<I,N> extra;
        for(int t=0;t<N;++t){
            for(int group:best(&router[t*1024],1024,2))
                for(int j=group*256;j<(group+1)*256;++j)if(mask[j])extra[t].push_back(dyn[j]);
        }
        // Online softmax over chunks, with one copy of each common chunk for all positions.
        float peak[N],sum[N]={};std::fill_n(peak,N,-INFINITY);
        auto accumulate=[&](const I &tok,int first,int end){
            if(tok.empty())return;
            auto lm=rows(model.output,tok),emb=rows(model.tok_embd,tok);
            for(int t=first;t<end;++t){
                F scores(tok.size());
                for(size_t j=0;j<tok.size();++j)scores[j]=beta*dot(&lm[j*H],&query[t*H],H);
                float p=std::max(peak[t],*std::max_element(scores.begin(),scores.end()));
                float ratio=std::exp(peak[t]-p);peak[t]=p;sum[t]*=ratio;
                float *y=&out[(t+1)*H];for(int j=0;j<H;++j)y[j]*=ratio;
                for(size_t j=0;j<tok.size();++j){
                    float a=std::exp(scores[j]-p);sum[t]+=a;
                    for(int d=0;d<H;++d)y[d]+=a*emb[j*H+d];
                }
            }
        };
        for(int i=0;i<8192;i+=1024)accumulate(I(core.begin()+i,core.begin()+i+1024),0,N);
        for(int i=0;i<N;++i){
            accumulate(extra[i],i,i+1);
            need(sum[i]>0&&std::isfinite(sum[i]),"codebook");
            for(int d=0;d<H;++d)out[(i+1)*H+d]/=sum[i];
        }
        return out;
    }
    void bridge(int l,F &h,const F &anchor,F &u,F &e,F &steer){
        S p="bridge.",i="."+std::to_string(l);
        auto a=rms(piece(h,0,(B-1)*H),w(p+"read_norms"+i+".weight"));
        auto gd=times(silu(lin(p+"read_gate"+i,a)),lin(p+"read_down"+i,a));
        a=plus(a,lin(p+"read_up"+i,gd),w(p+"read_res_scales")[l]);
        e=expectation(a,lin(p+"cluster_routers"+i,a),.5f+11.5f*sig(w(p+"raw_inv_temp")[l]),anchor);
        auto en=rms(e,w(p+"emb_norms"+i+".weight")),hn=rms(h,w(p+"state_norms"+i+".weight"));
        auto ag=causal(lin(p+"pfx_q",hn),lin(p+"pfx_k",en),lin(p+"pfx_v",en),8,512);
        auto msg=plus(ag,lin(p+"adj_v",en)),gate=plus(lin(p+"gate_q",hn),lin(p+"gate_e",en));
        auto cx=lin(p+"ctx_mods"+i,hn);
        const auto &gb=w(p+"gate_biases"),&rb=w(p+"rec_gate_biases");
        for(size_t j=0;j<msg.size();++j){
            float old=l?u[j]*sig(rb[(l-1)*512+j%512]):0;
            u[j]=old+msg[j]*sig(gate[j]+gb[l*512+j%512]);
            cx[j]=u[j]*(1+std::tanh(cx[j]));
        }
        auto update=lin(p+"write_projs"+i,cx);
        for(int t=0;t<B;++t){
            float *v=&h[t*H];
            float f=std::sqrt(std::max(1.e-30f,dot(v,v,H)/H))*w(p+"write_scales")[l];
            for(int j=0;j<H;++j)v[j]+=f*update[t*H+j];
        }
        steer=lin(p+"steer_out_projs"+i,cat(lin(p+"steer_e_projs"+i,en),u,B));
        float scale=w(p+"steer_scales")[l];for(float &v:steer)v*=scale;
    }
    I tail(const F &h,const F &e,const F &u,int token,int limit){
        const S p="tail_corrector.";
        F first=mm(model.output,piece(h,0,limit*H)),keys,values;
        I proposed;
        for(int t=0;t<limit;++t){
            auto candidates=best(&first[t*V],V,1024);
            auto emb=rows(model.tok_embd,{token}),lm=rows(model.output,{token});
            auto innov=cat(rms(plus(emb,piece(e,t*H,H),-1),w("bridge.innov_norm.weight")),
                           rms(piece(u,t*512,512),w("bridge.spine_norm.weight")));
            F m=plus(piece(h,t*H,H),lin("bridge.innov_up",silu(lin("bridge.innov_down",innov))));
            auto x=cat(cat(rms(m,w(p+"h_norm.weight")),rms(emb,w(p+"embed_norm.weight"))),
                       rms(lm,w(p+"lm_norm.weight")));
            m=plus(m,lin(p+"down_proj",times(silu(lin(p+"gate_proj",x)),lin(p+"up_proj",x))));
            auto mn=rms(m,w(p+"pfx_norm.weight"));
            append(keys,lin(p+"pfx_k",mn));append(values,lin(p+"pfx_v",mn));
            auto out=plus(m,lin(p+"pfx_o",causal(lin(p+"pfx_q",mn),keys,values,16,H)));
            auto bank=rows(model.output,candidates);
            float peak=-INFINITY;int id=-1;
            for(int j=0;j<1024;++j){
                float z=dot(&bank[j*H],out.data(),H);
                need(std::isfinite(z),"tail logits");
                if(z>peak){peak=z;id=candidates[j];}
            }
            need(id>=0&&id<V,"proposal");proposed.push_back(id);token=id;
        }
        return proposed;
    }
    I draft(int a,int token,int limit){
        if(disabled||limit<=0)return {};
        prune(a);
        if(a<=0||history.size()<size_t(std::min(a,3))||history.back().pos!=a-1||
           history.back().head.empty()){++skips;return {};}
        auto &r=history.back();
        if(a>2048)for(auto &s:r.score)if(s.empty()){++skips;return {};}
        auto *hybrid=dynamic_cast<llama_memory_hybrid_idx *>(target->get_memory());
        need(hybrid,"target memory");
        auto &mem=*hybrid;
        need(mem.get_mem_attn()&&mem.get_mem_recr()&&mem.get_mem_attn()->seq_pos_max(0)==a-1,"target position");
        auto raw=rows(model.tok_embd,{token});
        F aux,taps;
        for(int j=0;j<5;++j){
            append(aux,rms(r.taps[j],w("aux_fusion.norms."+std::to_string(j)+".weight")));
            append(taps,r.taps[j]);
        }
        append(taps,r.head);
        auto hprev=plus(r.head,lin("aux_fusion.up",silu(lin("aux_fusion.down",aux))));
        auto join=[&](const S &p){return cat(rms(raw,w(p+".enorm.weight")),rms(hprev,w(p+".hnorm.weight")));};
        F h=plus(raw,times(lin("mtp_slot0.eh_proj",join("mtp_slot0")),w("mtp_slot0.gate")));
        auto latent=silu(lin("slot_init.down",join("slot_init")));
        auto all=mm(matrices.at("slot_init.up"),latent);
        const float scale=std::sqrt(std::max(dot(raw.data(),raw.data(),H)/H,1.e-6f));
        auto &base=w("slot_init.slot_embed");
        for(int t=0;t<6;++t)for(int i=0;i<H;++i)
            h.push_back(scale*(base[t*H+i]+all[(t*6+t)*H+i]));
        auto ctx=lin("context_proj",taps);
        auto fusion=w("layer_fusion_weights");
        F e,u(B*512),steer(B*H);
        for(int l=0;l<5;++l){
            const S p="layers."+std::to_string(l)+".";
            F c=ctx;
            soft(&fusion[l*6],6);
            for(int j=0;j<6;++j)for(int i=0;i<H;++i)c[i]+=fusion[l*6+j]*taps[j*H+i];
            h=plus(h,times(lin(p+"ctx_inject_proj",rms(c,w("context_norm.weight"))),w(p+"ctx_inject_gate")));
            auto hn=rms(h,w(p+"input_layernorm.weight"));
            auto ak=lin(p+"attn_conv.kernel_projection",hn);
            F x=conv(p+"attn_conv",hn,ak,0),stats;
            F o=qsa(mem,l,a,p+"qsa_reader.",x,steer,stats);
            if(l>=2)o=plus(o,gdn(mem,l,a,p,x,steer,stats));
            h=plus(h,conv(p+"attn_conv",o,ak,1));
            hn=rms(h,w(p+"post_attention_layernorm.weight"));
            auto mk=lin(p+"mlp_conv.kernel_projection",hn);
            x=conv(p+"mlp_conv",hn,mk,0);
            auto y=lin(p+"mlp.down_proj",times(silu(lin(p+"mlp.gate_proj",x)),lin(p+"mlp.up_proj",x)));
            h=plus(h,conv(p+"mlp_conv",y,mk,1));
            if(l<4)bridge(l,h,raw,u,e,steer);
        }
        auto result=tail(rms(h,w("norm.weight")),e,u,token,limit);
        pending=a;++rounds;
        return result;
    }
};
} // namespace dsp244
