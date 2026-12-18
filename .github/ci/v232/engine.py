"""Append one reproducible patch to the pinned v23.1 series, without editing its inputs."""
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

    ctx='tools/server/server-context.cpp'
    slot='tools/server/server-slot-sched.cpp'
    ssd='tools/server/ps5lm-ssd.hpp'
    model='src/llama-model.cpp'
    updates['ggml/include/ps5lm-policy232.h']=(ci/'policy.hpp').read_text()
    updates['tools/server/ps5lm-identity232.hpp']=(ci/'identity.hpp').read_text()
    change('ggml/include/ps5lm-v13.h','PS5V23.1 run=','PS5V23.2 run=')
    for name in (ctx,model,ssd,slot):
        updates[name]='#include "ps5lm-policy232.h"\n'+(root/name).read_text()
    def after(name,a,b):change(name,a,a+b)
    def before(name,a,b):change(name,a,b+a)
    after(ctx,'#include "ps5lm-v23.h"','\n#include "ps5lm-identity232.hpp"')
    src=updates[ctx]
    first=src.index('const auto hash=[&](const std::string &name) {',src.index('uint64_t identity22() const'))
    end=src.index('for(const char *k:{"LLAMA_GATE_INP_QUANT"',first)
    change(ctx,src[first:end],'''std::vector<identity232::Part> files232{{params_base.model.path,1,0}};
        const char *np232=std::getenv("PS5LM_PART_COUNT");
        const int count232=np232?std::atoi(np232):0;
        bool complete232=count232>0 && count232<=65535;
        for(int i=1;complete232 && i<count232;i++){
            auto path=std::getenv(("PS5LM_PKG_PART_"+std::to_string(i)).c_str());
            if(!path || !*path){complete232=false;break;}
            files232.push_back({path,2,uint64_t(i)});
        }
        if(ctx_dft)files232.push_back({params_base.speculative.draft.mparams.path,3,0});
        if(!params_base.mmproj.path.empty())files232.push_back({params_base.mmproj.path,4,0});
        const auto *choice232=std::getenv("PS5LM_FILE_CHECK");
        const bool full232=choice232 && !std::strcmp(choice232,"Полный");
        const auto result232=complete232?identity232::identify(files232,"/data/PS5LM/file-hashes-v232.bin",
            disk_fast_hasher::active_mode_tag(),full232,h):identity232::Result{};
        const bool ok=complete232 && result232.ok;
        ps5lm13::log("files232 full=%d ok=%d reason=%s stored=%d count=%zu reused=%llu hashed=%llu bytes=%llu stat_us=%llu hash_us=%llu",
            int(full232),int(ok),complete232?result232.reason:"parts",int(result232.stored),files232.size(),
            (unsigned long long)result232.reused,(unsigned long long)result232.hashed,(unsigned long long)result232.bytes,
            (unsigned long long)result232.meta_us,(unsigned long long)result232.hash_us);
        const int draft232=ctx_dft ? int(llama_model_dflash_variant(llama_get_model(ctx_dft))) : -1;
        h.update(&draft232,sizeof draft232);
        ''')
    change(ctx,'"PS5LM_KPOOL","PS5LM_SHADOW","GGML_VK_RDNA2_MATVEC"','"PS5LM_KPOOL","PS5LM_SHADOW","PS5LM_QUANT","GGML_VK_RDNA2_MATVEC"')
    change(ctx,'const auto salt=ps5lm13::stats().run;','const auto salt=ps5lm13::stats().run^ps5lm13::us();')
    change(ctx,'mix("SYS22", 5);','mix("SYS32", 5);')
    after(ctx,'ps5lm22::fingerprint=package22;','\n        policy232::reset(ok?package22:0);')
    after(ctx,'task.role17=ps5lm17::role(req.headers,trace_kind);','''
                if(task.role17==ps5lm17::Role::chat && !task.tokens.has_mtmd && files.empty()){
                    const auto cmp232=policy232::synthetic.observe(req.headers,task.tokens);
                    if(cmp232.ready)ps5lm13::log("compare232 task=%d a=%zu b=%zu common=%zu equal=%d",
                        task.id,cmp232.a,cmp232.b,cmp232.lcp,int(cmp232.a==cmp232.b && cmp232.lcp==cmp232.a));
                }''')
    before(model,'rc = sceKernelAprWaitCommandBuffer(w_ids[cur_bank]);','''const auto w232=policy232::io.writes.load(),p232=policy232::io.profiles.load();
                    ''')
    after(model,'ps5lm13::apr().wait.fetch_add((uint64_t) w_us,std::memory_order_relaxed);','''
                    if(!rc)policy232::io.sample(w_us,w232,p232);''')
    after(ctx,'const char *role16 = "generic") {','''
        policy232::Option opt232(optional15 && !pinned && !sys_boundary && !prompt_pin14);''')
    after(ssd,'bool turn20=false;','\n    bool optional232=false;')
    after(ssd,'t->n13=cp.n_tokens;','\n            t->optional232=policy232::optional;')
    change(ssd,'const auto count=std::min(chunk15,v.size()-off);','''const auto count=policy232::io.chunk(!reading && ticket.optional232,std::min(chunk15,v.size()-off));
        if(!reading && ticket.cancelled())return false;''')
    before(ssd,'const size_t n=reading ? std::fread(data,1,count,f.local)','''policy232::Writing write232(policy232::io.writes,!reading);
        ''')
    after(ssd,'std::fwrite(data,1,count,f.local);','\n        write232.finish();')
    end23='ps5lm23::end(task->id,aborted13 || perf15.cancelled || ps5lm13::restart_needed());'
    before(ctx,end23,'''if(!aborted13 && !perf15.cancelled && task->role17==ps5lm17::Role::chat &&
                        perf15.first>perf15.started && stats.n_prompt_processed>=64 && stats.t_prompt_ms()>0)
                        policy232::prices.note(policy232::prefill,stats.n_prompt_processed,uint64_t(stats.t_prompt_ms()*1000));
                    auto &io232=policy232::io;
                    policy232::Writing profile232(io232.profiles,ps5lm22::detail());
                    ''')
    after(ctx,end23,'''
                    profile232.finish();
                    if(ps5lm22::detail()){
                        std::lock_guard<std::mutex> guard232(io232.lock);
                        ps5lm13::log("io232 task=%d profile=%llu idle_n=%llu idle95=%llu pair_n=%llu pair95=%llu tsv_n=%llu tsv95=%llu limit=%d delayed=%llu delay_us=%llu",
                            task->id,policy232::prices.profile,io232.idle.n,io232.idle.p95(),io232.busy.n,io232.busy.p95(),
                            io232.profile.n,io232.profile.p95(),int(io232.limit.load()),io232.postponed.load(),io232.delay.load());
                    }''')
    before(ctx,'ps5lm13::log("restore task=%d n=%zu ok=%d reason=%s ms=%llu",slot.task->id,','''if(sys_ok)policy232::prices.note(policy232::sys,e->size_seq+e->size_dft+e->size_spec,ps5lm13::us()-before13);
                                            ''')
    # Pure first pass through the actual eligibility and rollback planner.
    # Never hand a tentative index to the mutating load: reap/park may move states.
    head='tools/server/server-slot-sched.h'
    before(head,'int selected20=-1;', '''bool preview232=false;
    uint64_t leaving232=0;
    ''')
    change(slot,'''if (out_spec) { out_spec->clear(); }
    reap_shadow_spill(/*wait=*/false);''','''if (out_spec && !preview232) { out_spec->clear(); }
    if(!preview232)reap_shadow_spill(/*wait=*/false);''')
    after(slot,'ps5lm19::Rank best19;','''
        policy232::Candidate source232;
        bool timed232=false;''')
    change(slot,'if (lo>=0) best19.past=ps5lm19::plan(prompt,lcp_best,tokens_new.size(),covers?lo:INT32_MAX).n_past;','''if(lo>=0){
                const auto livePlan232=ps5lm19::plan(prompt,lcp_best,tokens_new.size(),covers?lo:INT32_MAX);
                best19.past=livePlan232.n_past;
                if(livePlan232.ckpt && livePlan232.ckpt->ssd11)source232.point=livePlan232.ckpt->ssd11->bytes();
            }''')
    change(slot,'if(sys.wins(best19))best19=sys;','''const policy232::Candidate sys232{policy232::sys,system_bytes22,0};
            if(policy232::better(sys,sys232,best19,source232,tokens_new.size(),leaving232,timed232)){
                best19=sys;source232=sys232;
            }''')
    change(slot,'const bool win=rank.wins(best19);','''const policy232::Candidate option232{ram19?policy232::ram:policy232::ssd,
                    ram19?uint64_t(it->prompt.n_tokens()):2*uint64_t(it->disk_size()),uint64_t(point_bytes)};
                const bool win=policy232::better(rank,option232,best19,source232,tokens_new.size(),leaving232,timed232);
                if(!preview232){
                    const auto est232=option232.time(rank,tokens_new.size(),leaving232);
                    ps5lm13::log("rank232 task=%d profile=%llu src=%d past=%d calibrated=%d cost_us=%.0f win=%d",
                        trace_id,policy232::prices.profile,int(option232.kind),rank.past,int(timed232),est232.us,int(win));
                }''')
    after(slot,'best19=rank;','source232=option232;')
    before(slot,'selected20 = it_best != states.end()', '''if(preview232)return paired19 && it_best==states.end() && live22>0 &&
            live22==prompt.n_tokens() && source232.kind==policy232::live && !source232.point &&
            live22<int(tokens_new.size()) && full_pair18(ctx_tgt,ctx_dft,id_slot,live22);
        ''')
    before(slot,'int restored19=it_best->prompt.n_tokens();','''const auto restoreStart232=policy232::now();
        policy232::U rollbackStart232=0,rollbackBytes232=0;
        ''')
    before(slot,'auto stage=it_best->prompt.clone();','''rollbackStart232=policy232::now();
            ''')
    after(slot,'restored19=r.n_past;','''
                if(r.ckpt->ssd11)rollbackBytes232=r.ckpt->ssd11->bytes();''')
    before(slot,'if (paired19 && restored19<prompt.n_tokens()) {','''if(paired19 && restored19==best19.past){
            const auto end232=policy232::now();
            const auto start232=rollbackStart232?rollbackStart232:end232;
            policy232::prices.note(source232.kind,source232.units,start232-restoreStart232);
            if(rollbackBytes232)policy232::prices.note(policy232::rollback,rollbackBytes232,end232-start232);
        }
        ''')
    a='const bool saved = !transient17 && slot.prompt_save(*prompt_cache, spec.get());'
    src=updates[ctx]
    start=src.index(a)
    mid=src.index('prompt_cache->selected20=-1;',start)
    end=src.index('const bool ok = slot.prompt_load(*prompt_cache, task.tokens',mid)
    change(ctx,src[start:end],src[mid:end]+'''const bool preview232=slots.size()==1 && !transient17 && paired12() &&
            !slot.prompt.tokens.empty() && !slot.prompt.tokens.has_media() && !task.tokens.has_media() &&
            get_task_lora(task).empty() && slot.lora.empty() && task.params.cache_prompt &&
            task.type==SERVER_TASK_TYPE_COMPLETION && !task.is_stateless() && task.n_tokens_shared==0;
        bool keep232=false,protected232=false;
        prompt_cache->leaving232=0;
        if(preview232){
            protected232=slot.protected18(*prompt_cache);
            prompt_cache->leaving232=protected232?0:slot.prompt.n_tokens();
            struct Preview232 {
                bool &flag;
                explicit Preview232(bool &f):flag(f){flag=true;}
                ~Preview232(){flag=false;}
            } guard232(prompt_cache->preview232);
            keep232=prompt_cache->load(slot.prompt,task.tokens,get_task_lora(task),slot.ctx_tgt,slot.ctx_dft,
                slot.id,nullptr,task.id,{});
        }
        const auto save232=ggml_time_us();
        const bool saved = !transient17 && !keep232 && !protected232 && slot.prompt_save(*prompt_cache, spec.get());
        if (transient17) slot.prompt_clear();
        const int64_t after_save = ggml_time_us();
        if(saved && preview232)policy232::prices.note(policy232::park,slot.prompt.n_tokens(),after_save-save232);
        if(preview232)ps5lm13::log("park232 task=%d profile=%llu live=%d protected=%d saved=%d preview_us=%lld save_us=%lld",
            task.id,policy232::prices.profile,int(keep232),int(protected232),int(saved),
            (long long)(save232-t_start),(long long)(after_save-save232));
        ''')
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
