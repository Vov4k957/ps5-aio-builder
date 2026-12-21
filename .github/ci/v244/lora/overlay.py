"""LoRA r1 and signed isolated draft trials over the #49 tree."""
from pathlib import Path
here=Path(__file__).resolve().parent
def sub(s,old,new):
    if s.count(old)!=1:raise ValueError((old[:76],s.count(old)))
    return s.replace(old,new)
def include(s):return '#include "ps5lm-lora1.hpp"\n'+s
def sweep(s):
    s=include(s)
    s=sub(s,'struct Packet {',(here/'check.inc').read_text()+'\nstruct Packet {')
    s=sub(s,'    char op=0;', '    char op=0; unsigned trial1=0; ltrial::Extra extra244{};')
    s=sub(s,'    Map m,u;',(here/'ticket.inc').read_text().rstrip())
    s=sub(s,'std::move(m),std::move(u),op};','std::move(m),std::move(u),op,trial1,extra244};')
    s=sub(s,'    bool eligible_boot=false,enabled=false,ready=false;', '''    bool eligible_boot=false,enabled=false,ready=false;
    unsigned trial1=0;
    bool broken1=false;''')
    s=sub(s,'owner=q.owner;step=q.step;', '''if(q.trial1 && (q.values!=p.confirmed||q.ui!=p.saved_ui24||
                    !start_lora1(q.trial1,q.owner,run)||!bind244(q.extra244))){broken1=true;return;}
                trial1=q.trial1;
                owner=q.owner;step=q.step;''')
    # A test ticket is one-shot. No promotion or live change, even to another scale.
    s=sub(s,'        nonce.clear();reason="ok";','''        if(trial1 && q.op!='b' && !(q.op=='r' && q.trial1==trial1 && q.extra244==ltrial::extra))return reject("trial_locked");
        if(q.trial1 && (q.values!=p.confirmed || q.ui!=p.saved_ui24 ||
            (q.op=='t' && active()) || (q.op=='r' && q.trial1!=trial1)))return reject("trial_profile");
        nonce.clear();reason="ok";''')
    return s
def app(s):
    return sub(s,'if(sweep.active())ps5lm13::log("sweep15 boot', '''ps5lm13::log("lora1 protocol=1");
    if(sweep.broken1){
        ps5lm13::log("lora1 rejected=init");
        sceSystemServiceLoadExec("/app0/eboot.bin",nullptr);
        return 1;
    }
    if(sweep.active())ps5lm13::log("sweep15 boot''')
def common(s):
    return sub(include(s),'lora.reset(llama_adapter_lora_init(model, la.path.c_str()));','''if(ltrial::trial.test){
            lora.reset(ltrial::trial.load(la.path,[&](std::FILE*f){
                return llama_adapter_lora_init_from_file_ptr(model,f);
            }));
        } else lora.reset(llama_adapter_lora_init(model, la.path.c_str()));''')
def graph(s):
    return sub(include(s),'if (!(flags & TENSOR_SKIP) && enable_merge) {\n            layer.ffn_gate_up_shexp',
        'if (!(flags & TENSOR_SKIP) && enable_merge && !ltrial::split()) {\n            layer.ffn_gate_up_shexp')
def experts(s):
    # Match the conservative path used for real LoRAs on both trial controls as well.
    return sub(include(s),'arch==LLM_ARCH_QWEN4EXP && loras->empty() && !weight_before_ffn',
        'arch==LLM_ARCH_QWEN4EXP && !ltrial::trial.test && loras->empty() && !weight_before_ffn')
def server(s):
    s=include(s)
    s=sub(s,'params_base = params;', '''params_base = params;
        if(ltrial::trial.test){
            if(is_resume || !params_base.speculative.has_dft() || !ltrial::trial.prepare(params_base) ||
               params_base.cache_disk_dir.empty() || params_base.speculative.types.size()!=1 ||
               params_base.speculative.types.front()!=COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2)return false;
            if(ltrial::extra.draft)params_base.speculative.draft.mparams.path=ltrial::extra.path();
            view233::store.clear();
        }''')
    s=sub(s,'llama_init = common_init_from_params(params_base);','''llama_init = common_init_from_params(params_base);
        if(ltrial::trial.test && (!llama_init || !ltrial::trial.valid(params_base.lora_adapters)))return false;''')
    a='common_params params_dft = common_base_params_to_speculative(params_base);'
    s=sub(s,a,a+'''
                if(ltrial::trial.test)params_dft.lora_adapters.clear();''')
    # DFlash2 is a separate, unchanged draft. The verifier still uses target logits.
    a='identity22(&early2312);'
    s=sub(s,a,'''if(ltrial::trial.test){
            if(!ctx_dft || !ctx_tgt || llama_model_dflash_variant(llama_get_model(ctx_dft))!=LLAMA_DFLASH_VARIANT_DFLASH2)
                return false;
            ps5lm13::log("experiment244 case=%d mode=%u draft=%u isolated=1",ltrial::trial.test->code,
                ltrial::extra.mode,ltrial::extra.draft);
            ps5lm13::log("lora1 case=%d target=%zu draft=0 split=%d",ltrial::trial.test->code,
                         params_base.lora_adapters.size(),int(ltrial::split()));
        }
        '''+a+'if(ltrial::trial.test && !package22)return false;')
    # Keep package content validation independent of the trial, then bind persistent and live fingerprints.
    a='h.update(&draft232,sizeof draft232);'
    s=sub(s,a,a+'''
        if(ltrial::trial.test){
            if(!ok)return 0;
            h.update(ltrial::trial.id.data(),ltrial::trial.id.size());
        }''')
    s=sub(s,'get_task_lora(task).empty() && slot.lora.empty() && task.params.cache_prompt',
       '''ltrial::trial.same(get_task_lora(task),slot.lora) &&
            (!ltrial::trial.test || (task.params.lora.empty() && ltrial::trial.same(slot.lora,slot.prompt.lora))) &&
            task.params.cache_prompt''')
    s=sub(s,'task->params.cache_prompt && lora.empty() &&',
       '''task->params.cache_prompt && (ltrial::trial.test ?
                          (task->params.lora.empty() && ltrial::trial.same(lora,prompt.lora)) : lora.empty()) &&''')
    # Give trials their own generation range, below the JS safe-integer limit.
    a='policy232::reset(ok?package22:0);'
    s=sub(s,a,a+'if(ltrial::trial.test)view233::store.rebase1(package22);')
    s=sub(s,'auto task_loras = get_task_lora(task);','''if(ltrial::trial.test && !task.params.lora.empty()){
            send_error(task,"trial profile locked",ERROR_TYPE_INVALID_REQUEST);return false;
        }
        auto task_loras = get_task_lora(task);''')
    a='this->post_lora_adapters = [this](const server_http_req & req) {\n        auto res = create_response();'
    s=sub(s,a,a+'''
        if(ltrial::trial.test){
            res->error(format_error_response("trial profile locked",ERROR_TYPE_INVALID_REQUEST));
            return res;
        }''')
    # HTTP slot endpoints keep their own copy of params. Restrict explicit save/restore as well.
    a='params.slot_save_path + filename'
    if a not in s:raise ValueError('review explicit slot paths')
    s=s.replace(a,'(ltrial::trial.test ? ltrial::trial.root+"/slots/" : params.slot_save_path) + filename')
    s=sub(s,'"/data/PS5LM/file-hashes-v232.bin"', '(ltrial::trial.test ? ltrial::trial.root+"/hashes.bin" : std::string("/data/PS5LM/file-hashes-v232.bin"))')
    s=sub(s,'if(!key.id)return;', 'if(!key.id || ltrial::trial.test)return;')
    return s
def view(s):
    a='    void clear(){std::lock_guard<std::mutex> g(mutex);previous={};}'
    return sub(s,a,a+'''
    void rebase1(U profile){
        std::lock_guard<std::mutex> g(mutex);previous={};
        epoch=((profile&0xffffffffULL)+1)<<20;
    }''')
