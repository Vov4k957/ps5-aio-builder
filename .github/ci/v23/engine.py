"""Append one reproducible patch to the pinned v22 series, without editing its inputs."""
from pathlib import Path
import difflib, sys
ci = Path(__file__).resolve().parent

def build(root, output):
    updates = {}
    def change(name, old, new, count=1):
        if name not in updates:
            updates[name] = (root/name).read_text()
        s = updates[name]
        if s.count(old) != count:
            raise ValueError((name, old, s.count(old), count))
        updates[name] = s.replace(old, new)

    inc = '#include "ps5lm-v23.h"'
    updates["ggml/include/ps5lm-v23.h"] = (ci/"telemetry.hpp").read_text()
    change("ggml/include/ps5lm-v13.h", "PS5V22 run=", "PS5V23.1 run=")
    srv = "tools/server/server-context.cpp"
    change(srv, '#include "ps5lm-v22.h"', inc)
    begin = 'ps5lm22::role=slots.size()==1 ? int(slot.task->role17)+1 : 0;'
    change(srv, begin, '''ps5lm23::begin(slot.task->id,slots.size()==1);
            '''+begin)
    change(srv,'if(ps5lm22::detail() && !aborted13 && !ps5lm13::restart_needed()){',
           'if(ps5lm22::detail() && ps5lm23::eligible(task->id,aborted13 || perf15.cancelled || ps5lm13::restart_needed())){')
    change(srv,'if(!aborted13 && !ps5lm13::restart_needed())ps5lm22::drain(task->id);',
           'ps5lm23::end(task->id,aborted13 || perf15.cancelled || ps5lm13::restart_needed());')
    change(srv,'ps5lm22::phase=0;', 'ps5lm22::phase=0;ps5lm22::role=0;')
    anchor = 'slot.smpl.reset(common_sampler_init(model_tgt, task.params.sampling));'
    change(srv,anchor,anchor+'''
                if(ps5lm22::detail() && task.type==SERVER_TASK_TYPE_COMPLETION)
                    ps5lm13::log("reason23 task=%d role=%d valid=%d open=%d closed=%d prompt_B=%zu budget=%d ctl=%d predict=%d",
                        int(task.id),int(task.role17)+1,int(o22.valid),int(o22.in),int(o22.closed),
                        size_t(cfg22.generation_prompt.size()),int(cfg22.reasoning_budget_tokens),
                        int(cfg22.reasoning_control),int(task.params.n_predict));''')
    anchor='common_speculative_draft(spec.get());'
    change(srv,anchor,'''ps5lm23::Phase draft23(4,0); // actual graph rows recorded separately
                '''+anchor+'''
                draft23.finish(true);''')
    anchor='ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());'
    change(srv,anchor,'''ps5lm23::Phase target23(ps5lm22::index(),batch.view.size());
                '''+anchor)
    marker=anchor+'''
                if (ret == 0 && has_output) {
                    llama_synchronize(ctx_tgt);
                }'''
    change(srv,marker,marker+'''
                target23.finish(ret==0);''')

    moe="src/llama-moe-cache.cpp"
    change(moe,'#include "ps5lm-v22.h"',inc)
    change(moe,'int probe_next22=-1,probe_n22=0;', '''ps5lm13::U probe_epoch23=0, overlap_epoch23=0;
    int probe_next22=-1,probe_n22=0;''')
    change(moe,'if(probe_next22==il && probe_n22==nt13) {','''if(probe_epoch23!=ps5lm23::epoch())probe_next22=-1;
            probe_epoch23=ps5lm23::epoch();
            if(probe_next22==il && probe_n22==nt13) {''')
    anchor='r.group=l.ig;r.plan+=ggml_time_us()-t_plan0;'
    change(moe,anchor,anchor+'''
            ps5lm23::plan(n_hit,fills.size()+cpu.size());
            if(ps5lm23::current && kind==0)++ps5lm23::current->plain;''')
    anchor='ovl.active         = true;'
    change(moe,anchor,'''overlap_epoch23=ps5lm23::epoch();
            if(auto *b23=ps5lm23::current){++b23->split_a;b23->zero+=fills.empty();}
            '''+anchor)
    anchor='GGML_ASSERT(ovl.active && ovl.il == il);'
    change(moe,anchor,anchor+'''
            if(ps5lm23::current && ps5lm23::owns(overlap_epoch23))++ps5lm23::current->split_b;''')
    anchor='v.bytes+=ovl.bytes;v.io+=dt_us;'
    change(moe,anchor,'''if(ps5lm23::owns(overlap_epoch23)){
                        '''+anchor+'''
                        ps5lm23::ready(overlap_epoch23,ovl.n_ranges,ovl.bytes,ggml_time_us()-t_fin0);
                    }else if(ps5lm23::current)ps5lm23::request.bad=true;''')
    for anchor,byte,dt in [('v.bytes+=bytes;v.io+=dt_us;','bytes','dt_us'),
                           ('v.bytes+=used;v.io+=dt15;','used','dt15')]:
        change(moe,anchor,anchor+f'''
                    ps5lm23::ready(ps5lm23::epoch(),reqs.size(),{byte},{dt});''')

    model="src/llama-model.cpp"
    change(model,'#include "ps5lm-v15.h"',inc)
    import re
    slot=re.search(r'struct pf_slot \{[^}]*?buf_off;[ \t]*\n    \};',updates[model])
    if not slot: raise ValueError('unknown pf_slot')
    change(model,slot[0],slot[0][:-6]+'''        mutable bool used23=false;
    };''')
    anchor='pf_bank & bk = pf_banks[next];'
    change(model,anchor,anchor+'''
        if(auto *b23=ps5lm23::current; b23 && bk.valid){
            for(const auto &s:bk.slots)if(!s.used23){++b23->unused;b23->stale+=s.a_len;}
        }''')
    anchor='const pf_slot & s  = bk.slots[m.slot_idx];'
    change(model,anchor,anchor+'''
                s.used23=true;''')
    anchor='const int rc = sceKernelAprWaitCommandBuffer(pf_banks[b].cmd_id);'
    change(model,anchor,anchor+'''
            if(ps5lm23::current)++ps5lm23::current->waits;''')
    for anchor,add in [
        ('ps5lm15::add(ps5lm15::counters().pf_submit_bytes,used);','ranges_pf+=bk.slots.size()'),
        ('ps5lm15::add(ps5lm15::counters().sync_submit_bytes,last13.buf_off+last13.a_len);','ranges_sync+=w.end-w.beg'),
        ('copier.run(copy_jobs_tmp, pf_copy_bytes);','copy+=ggml_time_us()-tc0'),
        ('copier.run(copy_jobs_tmp, total_bytes);','copy+=ggml_time_us()-tc0')]:
        change(model,anchor,anchor+'\n            if(ps5lm23::current)ps5lm23::current->'+add+';')

    backend="ggml/src/ggml-backend.cpp"
    change(backend,'#include "ps5lm-calibrate.hpp"','#include "ps5lm-calibrate.hpp"\n'+inc)
    anchor='const int pos22=ps5lm22::pick(&split->graph);'
    change(backend,anchor,anchor+'''
            if(auto *b23=ps5lm23::current; b23 && ps5lm22::index()==4){
                for(int j23=0;j23<split->graph.n_nodes;++j23){
                    const auto *t23=split->graph.nodes[j23];
                    if(t23->op==GGML_OP_MUL_MAT && t23->src[0] &&
                       (std::strstr(t23->src[0]->name,"output.weight") || std::strstr(t23->name,"result_output"))){
                        ++b23->head;b23->head_rows+=t23->ne[1];
                    }
                }
            }
            const auto submit23=ps5lm23::dispatch();''')
    anchor=': ps5lm22::measure(split_backend,&split->graph,pos22);'
    change(backend,anchor,anchor+'''
            if(submit23 && ps5lm23::current){
                const auto dt23=ps5lm13::us()-submit23;
                ps5lm23::current->host_submit+=dt23;
                if(pos22>=0){++ps5lm23::current->samples;ps5lm23::current->sample_time+=dt23;}
            }''')
    vk='ggml/src/ggml-vulkan/ggml-vulkan.cpp'
    change(vk,'#include "ps5lm-v22.h"',inc)
    anchor='const bool use_sparse = !disable_sparse && n_kv_max > 0 && mask &&'
    code=updates[vk]
    at=code.index(anchor)
    expr=code[at:code.index(';',at)+1]
    change(vk,expr,expr+'''
    // Pipeline selection, including prerecording. This is not a GPU timer.
    if(auto *b23=ps5lm23::current; b23 && n_kv_max>0){
        if(use_sparse)++b23->sparse;else ++b23->dense;
    }''')
    with output.open('w') as f:
        for name,new in sorted(updates.items()):
            path=root/name
            before=path.read_text() if path.exists() else ''
            if before==new:raise ValueError(name)
            f.write(f'diff --git a/{name} b/{name}\n')
            if not before:f.write('new file mode 100644\n')
            f.writelines(difflib.unified_diff(before.splitlines(True),new.splitlines(True),
                                             'a/'+name if before else '/dev/null','b/'+name))
if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
