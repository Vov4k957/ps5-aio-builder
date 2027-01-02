// SPDX-License-Identifier: MIT
#pragma once
#include "ps5lm-reap.h"
#include "ggml-backend.h"

namespace reap1 {
struct Cut { int end=0; unsigned ranks=0; };
inline Cut cut(ggml_cgraph *graph,int pos22){
    // Exit before touching TLS or scanning graph nodes in normal stats.
    if(!enabled())return {};
    auto &s=req.sample;
    if(!s.left)return {};
    if(!ps5lm23::current || !ps5lm23::owns(req.epoch) || ps5lm23::request.task!=req.task ||
       ps5lm22::index()!=s.phase){req.discard();return {};}
    for(int i=0;i<graph->n_nodes;i++){
        const auto *t=graph->nodes[i];
        if(t->op!=GGML_OP_MUL)continue;
        int layer=-1;
        unsigned mask=s.left;
        if(std::sscanf(t->name,"reap1_hit-%d",&layer)==1)mask&=~s.miss;
        else if(std::sscanf(t->name,"reap1_miss-%d",&layer)==1)mask&=s.miss;
        else if(std::sscanf(t->name,"reap1_all-%d",&layer)!=1 &&
                std::sscanf(t->name,"ffn_moe_weighted-%d",&layer)!=1)continue;
        if(layer!=s.layer || !mask)continue;
        // Never compete with the original v22 probe or split a zero-miss skip.
        if(pos22>=0){s.left&=~mask;return {};}
        return {i+1,mask};
    }
    return {};
}
inline void observe(const ggml_tensor *out,unsigned ranks){
    const auto &s=req.sample;
    const auto *g=out->src[1]; // actual RHS of the last ggml_mul, including norm and scale
    if(!g || !out->data || !g->data || g->data==out->data || out->type!=GGML_TYPE_F32 ||
       g->type!=GGML_TYPE_F32 || g->ne[0]!=1 || g->ne[1]!=s.k || g->ne[2]!=s.tokens ||
       g->ne[3]!=1 || out->ne[0]<2 || out->ne[0]>16384 || out->ne[1]!=s.k ||
       out->ne[2]!=s.tokens || out->ne[3]!=1 || !ggml_is_contiguous(g) ||
       !ggml_is_contiguous(out)){++req.dropped;return;}
    const size_t width=size_t(out->ne[0]),offset=size_t(s.row)*s.k;
    float gates[K]{};
    // Only copy individual weighted vectors, never the shared expert or reduced sum.
    // Heap scratch avoids an extra 64 KiB scheduler stack frame.
    std::vector<float> row(width);
    ggml_backend_tensor_get(g,gates,offset*sizeof(float),s.k*sizeof(float));
    for(int j=0;j<s.k;j++)if(ranks&(1u<<j)){
        ggml_backend_tensor_get(out,row.data(),(offset+j)*width*sizeof(float),width*sizeof(float));
        if(!add(j,gates[j],row.data(),width))++req.dropped;
    }
}
inline ggml_status run(ggml_backend_t backend,ggml_cgraph *graph,Cut c){
    auto prefix=ggml_graph_view(graph,0,c.end);
    const auto status=ggml_backend_graph_compute_async(backend,&prefix);
    if(status!=GGML_STATUS_SUCCESS){req.discard();return status;}
    // Explicit sample mode only. At this boundary the weighted output is live; reductions can reuse it next.
    ggml_backend_synchronize(backend);
    try{observe(graph->nodes[c.end-1],c.ranks);}catch(...){++req.dropped;}
    req.sample.left&=~c.ranks;
    if(c.end==graph->n_nodes)return status;
    auto suffix=ggml_graph_view(graph,c.end,graph->n_nodes);
    return ggml_backend_graph_compute_async(backend,&suffix);
}
} // namespace reap1
