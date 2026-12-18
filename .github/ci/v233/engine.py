"""Generate the final delta after the pinned v23.2 checks."""
from pathlib import Path
import difflib,sys
ci=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:])
ctx="tools/server/server-context.cpp"
task="tools/server/server-task.h"
hdr="ggml/include/ps5lm-v13.h"
updates={k:(root/k).read_text() for k in [ctx,task,hdr]}
updates["tools/server/ps5lm-view233.hpp"]=(ci/"view.hpp").read_text()
def replace(f,a,b):
    if updates[f].count(a)!=1:raise ValueError((f,a,updates[f].count(a)))
    updates[f]=updates[f].replace(a,b)
def after(f,a,b):replace(f,a,a+b)
replace(hdr,'PS5V23.2 run=','PS5V23.3 run=')
after(task,'ps5lm17::Role role17 = ps5lm17::Role::chat;','\n    std::string view233_key;')
after(ctx,'#include "ps5lm-identity232.hpp"','\n#include "ps5lm-view233.hpp"')
after(ctx,'task.role17=ps5lm17::role(req.headers,trace_kind);','''
                if(task.params.stream && !task.tokens.has_mtmd && files.empty() && task.params.n_cmpl==1){
                    task.view233_key=view233::key(req.headers);
                    if(!task.view233_key.empty())task.params.return_progress=true;
                }''')
after(ctx,'policy232::reset(ok?package22:0);','view233::store.clear();')
after(ctx,'ps5lm23::begin(slot.task->id,slots.size()==1);','view233::store.clear();')
old='read11=open_point11(reuse.ckpt,slot.task->id,scratch,&slot.perf15);'
replace(ctx,old,'const auto read233=policy232::now();\n                                    '+old)
a='(read11->n_tokens==reuse.n_past && restore_pair12(*read11,slot,false)))) break;'
replace(ctx,a,a[:-6]+'''{
                                        if(paired12() && reuse.ckpt->ssd11)
                                            policy232::prices.note(policy232::rollback,reuse.ckpt->ssd11->bytes(),policy232::now()-read233);
                                        break;
                                    }''')
a='perf15.finish(task->id,task->queued13,aborted13);'
after(ctx,a,'''
                    if(!task->view233_key.empty() && task->role17==ps5lm17::Role::chat &&
                        !aborted13 && !perf15.cancelled && !ps5lm13::restart_needed() &&
                        ctx_tgt && ctx_dft && task->params.cache_prompt && lora.empty() &&
                        !task->n_tokens_shared && !task->is_stateless() && !prompt.tokens.has_media() &&
                        llama_state_seq_park_is_compact(ctx_tgt) &&
                        llama_model_dflash_variant(llama_get_model(ctx_dft))==LLAMA_DFLASH_VARIANT_DFLASH2){
                        const auto mt233=llama_get_memory(ctx_tgt),md233=llama_get_memory(ctx_dft);
                        const int64_t n233=mt233?int64_t(llama_memory_seq_pos_max(mt233,id))+1:0;
                        if(mt233 && md233 && n233>0 && n233<=131072 && size_t(n233)<=prompt.tokens.size() &&
                           ps5lm19::positioned(n233,llama_memory_seq_pos_min(mt233,id),n233-1) &&
                           ps5lm18::pair_shape(n233,n233-1,llama_memory_seq_pos_min(md233,id),
                             llama_memory_seq_pos_max(md233,id),llama_model_n_swa(llama_get_model(ctx_dft)))){
                            view233::Snapshot v233;
                            v233.owner=task->view233_key;v233.prices=policy232::prices;
                            v233.tokens.reserve(size_t(n233));
                            for(int64_t j=0;j<n233;++j)v233.tokens.push_back(prompt.tokens[j]);
                            for(const auto&c233:prompt.checkpoints){
                                if(c233 && c233->ssd11 && c233->n_tokens<=n233 &&
                                   c233->ssd11->state.load()==1 && !c233->ssd11->cancelled() &&
                                   ps5lm19::plausible(*c233,int(c233->n_tokens)))
                                    v233.points.push_back({uint64_t(c233->n_tokens),c233->ssd11->bytes()});
                            }
                            view233::store.publish(std::move(v233));
                        }
                    }''')
a='n_tokens = tokenize_mixed(ctx_server.vocab, prompt, true, true).size();'
replace(ctx,a,'''const auto tokens233=tokenize_mixed(ctx_server.vocab, prompt, true, true);
        n_tokens=tokens233.size();
        const auto viewKey233=view233::key(req.headers);
        if(is_oai && !viewKey233.empty()){
            const auto q=view233::store.read(viewKey233,tokens233);
            json response233={{"input_tokens",static_cast<int64_t>(n_tokens)},{"object","response.input_tokens"},
                {"ps5lm233",{{"epoch",q.epoch},{"common",q.lcp},{"past",q.past},{"cost",q.cost},{"per",q.per}}}};
            res->ok(response233);
            return res;
        }''')
with out.open("w") as f:
    for name,new in sorted(updates.items()):
        path=root/name
        before=path.read_text() if path.exists() else ''
        f.write(f'diff --git a/{name} b/{name}\n')
        if not before:f.write('new file mode 100644\n')
        f.writelines(difflib.unified_diff(before.splitlines(True),new.splitlines(True),
            'a/'+name if before else '/dev/null','b/'+name))
