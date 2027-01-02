"""Sparse, post-routing expert measurements for the existing 0140 overlay."""
from pathlib import Path
from edit import once

HERE = Path(__file__).resolve().parent
HEADERS = {'ggml/include/ps5lm-reap.h': 'reap.h',
           'ggml/src/ps5lm-reap-backend.hpp': 'reap-backend.hpp'}


def task(s):
    s = once(s, '    bool bench_trace2=false;', '''    int reap_class=0, reap_source=0;
    bool bench_trace2=false;''')
    return once(s, '        copy.role17 = role17;', '''        copy.role17 = role17;
        copy.reap_class=reap_class;copy.reap_source=reap_source;''')


def server(s):
    s = once(s, '            task.entered2311=entered2311;', '''            const auto label_reap=reap1::enabled()?reap1::label(data):reap1::Label{};
            task.reap_class=label_reap.id;task.reap_source=label_reap.source;
            task.entered2311=entered2311;''')
    a = '            ps5lm22::role=slots.size()==1 ? int(slot.task->role17)+1 : 0;'
    return once(s, a, a+'''
            reap1::begin(slot.task->id,ps5lm23::epoch(),slots.size()==1,
                         {slot.task->reap_class,slot.task->reap_source});''')


def stamp(s):
    a = 'inline void drain(int task) {\n    if(!detail()) return;\n    auto start=us();'
    return once(s, a, a.replace('int task)', 'int task, U *stamp_us=nullptr)')+
                '\n    if(stamp_us)*stamp_us=start;')


def telemetry(s):
    a = '#include "ps5lm-v22.h"'
    s = once(s, a, a+'\n#include "ps5lm-reap.h"')
    s = once(s, '    U flush_final=0;', '    U flush_final=0,stamp_reap=0;')
    s = once(s, 'ps5lm22::drain(id);', 'ps5lm22::drain(id,&stamp_reap);')
    return once(s, '    if(closing236)closing236(ok);', '''    if(closing236)closing236(ok);
    reap1::finish(id,epoch(),ok,stamp_reap);''')


def cache(s):
    a = '        prof.t_plan += ggml_time_us() - t_plan0;'
    return once(s, a, a+'''
        if(reap1::enabled() && reap1::req.task>=0 && ps5lm23::current){
            // The benchmark can replace the router IDs. Require the real top-k lineage.
            const auto *top=sel->src[0];
            if(top->op==GGML_OP_CONT)top=top->src[0];
            int orig=-1;
            const bool routed=top && std::sscanf(top->name,"ffn_moe_topk-%d",&orig)==1 && orig==il;
            reap1::plan(ps5lm23::epoch(),ps5lm23::request.task,ps5lm22::index(),il,
                        sel->src[0]->ne[1],n_used,ids.data(),ids.size(),fills,routed);
        }''')


def graph(s):
    a = '#include "llama-graph.h"'
    s = once(s, a, a+'\n#include "ps5lm-v22.h"')
    # Label the previously unnamed overlap products. The ordinary branch already
    # has ffn_moe_weighted-il. No new graph nodes, callbacks or tensor lifetimes.
    s = once(s, 'auto reduce_weighted = [&](ggml_tensor * exp_t)',
             'auto reduce_weighted = [&](ggml_tensor * exp_t, const char *part="all")')
    a = '                exp_t = ggml_mul(ctx0, exp_t, weights);'
    s = once(s, a, a+'''
                if(ps5lm22::collect())ggml_format_name(exp_t,"reap1_%s-%d",part,il);''')
    s = once(s, 'reduce_weighted(hit_exp)', 'reduce_weighted(hit_exp,"hit")')
    return once(s, 'reduce_weighted(miss_exp)', 'reduce_weighted(miss_exp,"miss")')


def backend(s):
    a = '#include "ps5lm-v23.h"'
    s = once(s, a, a+'\n#include "ps5lm-reap-backend.hpp"')
    a = '            enum ggml_status ec = pos22<0 ? ggml_backend_graph_compute_async(split_backend, &split->graph)'
    return once(s, a, '''            const auto reap_cut=reap1::cut(&split->graph,pos22);
            enum ggml_status ec = reap_cut.end ? reap1::run(split_backend,&split->graph,reap_cut)
                                           : pos22<0 ? ggml_backend_graph_compute_async(split_backend, &split->graph)''')
