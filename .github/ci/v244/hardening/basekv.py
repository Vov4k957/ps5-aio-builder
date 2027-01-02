"""Post-0140 anchors for BASE KV transfer. No inference from guard244 alone."""
from edit import once
from sd2 import text


def task(t):
    a = '    uint64_t session15 = 0;'
    return once(t, a, '    std::string base_sid,receipt_sid;\n'+a)


def context(t):
    a = '                            llama_model_n_embd(model_dft), llama_model_n_swa(model_dft), unsigned(count));'
    t = once(t,a,a+'''
                    if(sd2::bus.enabled){
                        sd2::Bus::Guard lock(sd2::bus.mu);sd2::bus.layers6=llama_model_n_layer(model_tgt);
                    }''')
    a = '                const auto mix=ltrial::captured_mix.load(),mean=ltrial::captured_mean.load();'
    t = once(t,a,a+'''
                if(sd2::bus.enabled){
                    sd2::Bus::Guard lock(sd2::bus.mu);
                    sd2::bus.tap6={{"id",d.draft_sha},{"mode",d.tap_mode},{"source",d.mean?"hc_mean":"attn_mix"},
                        {"origin",d.origin},{"causal",d.causal},{"mix_mask",unsigned(mix)},{"mean_mask",unsigned(mean)}};
                }''')
    a = '                task.session15=ps5lm15::session_key(req.headers);'
    t = once(t, a, a+'''
                if(task.session15)task.receipt_sid=sd2::session_digest(req.headers);
                if(task.session15 && task.params.n_cmpl==1 && task.type==SERVER_TASK_TYPE_COMPLETION &&
                   task.role17==ps5lm17::Role::chat && !task.tokens.has_mtmd && files.empty())
                    task.base_sid=task.receipt_sid;''')
    a = '    uint64_t slot_change244 = 0;'
    t = once(t, a, a+'\n    std::string base_sid,base_guard;\n    int base_final=-1;')
    a = '        slot.aborted13=slot.checked13=false;'
    t = once(t, a, a+'\n        slot.base_final=-1;')
    a = '        sd2::bus.final(slot.task->id);'
    t = once(t, a, a+'\n        slot.base_final=slot.task->id;')
    a = '    void prompt_clear() {'
    t = once(t, a, a+'\n        base_sid.clear();base_guard.clear();')
    a = '            reset();\n\n            callback_on_release(id);'
    t = once(t, a, '''            const bool bind_base=base_final>=0 && base_final==task->id && !aborted13 && !perf15.cancelled &&
                !task->is_child() && !task->is_stateless() && !task->base_sid.empty() &&
                !prompt.tokens.empty() && !prompt.tokens.has_media();
            reset();
            base_sid=bind_base?task_prev->base_sid:std::string{};
            base_guard=bind_base?slot_guard244():std::string{};

            callback_on_release(id);''')
    a = '    int64_t maybe_presave_idle_slots() {'
    t = once(t, a, a+'\n        if(sd2::bus.kv_busy())return -1;')
    a = '    size_t load_slot_draft(const std::string & filepath, size_t offset, server_slot & slot) const {'
    t = once(t, a, a.replace('slot) const', 'slot, bool strict_base=false) const'))
    t = once(t, 'return paired12() ? 0 : n_read;', 'return (strict_base || paired12()) ? 0 : n_read;')
    a = '        queue_tasks.on_update_slots([this]() {\n'
    t = once(t, a, a+'            if(sd2::bus.kv_work.exchange(false))service_base();\n')
    a = '        slot.aborted13=slot.checked13=false;'
    t = once(t, a, a+'''
        if(sd2::bus.enabled){
            auto& b=sd2::bus;sd2::Bus::Guard lock(b.mu);
            ++b.tasks6;b.task_memory6=nullptr;
            b.active6={{"task",slot.task->id},{"slot",slot.id},{"started_us",sd2::now()}};
        }''')
    a = '            reset();\n            base_sid=bind_base'
    t = once(t, a, '''            if(sd2::bus.enabled){
                auto& b=sd2::bus;sd2::Bus::Guard lock(b.mu);
                b.session6=task->receipt_sid;
                b.task6={{"schema","ps5lm-task-v1"},{"run",b.run},{"epoch",b.epoch},{"task",task->id},
                    {"slot",id},{"kind",int(task->role17)+1},{"run_tasks",b.tasks6},
                    {"sid_sha256",b.session6},{"eval",stats.n_prompt_processed},{"cached",stats.n_prompt_cached},
                    {"output",stats.n_gen},{"truncated",truncated},{"cancelled",aborted13 || perf15.cancelled},
                    {"held",ps5lm13::restart_needed()},{"n_ctx",n_ctx},{"memory",b.task_memory6},
                    {"finished_us",sd2::now()},{"started_us",b.active6["started_us"]},
                    {"elapsed_ms",perf15.started?sd2::J((ps5lm13::us()-perf15.started)/1000):sd2::J(nullptr)}};
                b.active6=nullptr;b.slot6=nullptr;
            }
'''+a)
    a = '            base_guard=bind_base?slot_guard244():std::string{};'
    t = once(t, a, a+'''
            if(sd2::bus.enabled){
                auto& b=sd2::bus;sd2::Bus::Guard lock(b.mu);
                b.task6["guard"]=slot_guard244();
            }''')
    a = '            if(sd2::bus.kv_work.exchange(false))service_base();'
    t = once(t,a,a+'''
            if(sd2::bus.enabled && slots.size()==1 && !slots.front().is_processing()){
                auto& s=slots.front();
                auto& b=sd2::bus;sd2::Bus::Guard lock(b.mu);
                b.slot6={{"id",s.id},{"guard",s.slot_guard244()},
                         {"counts",{s.prompt.tokens.size(),s.view17.chat}}};
                b.model6=mctx!=nullptr;
            }''')
    a = '    bool process_single_task(server_task && task, bool is_yielding) {'
    return '#include "ps5lm-base-kv.hpp"\n'+once(t, a, text('base-kv-context.inc')+'\n'+a)


def queue(t):
    t = once(t, 'if (should_sleep()) {', 'if (should_sleep() && sd2::bus.allow_sleep()) {')
    t = once(t, '                sleeping = false;', '                sleeping = false;\n                sd2::bus.awake();')
    # Keep the existing scheduler and task order. Bound idle waits only on
    # an SD2-capable title. A timeout alone does not cause an update/decode.
    t = once(t, 'if (!running || !queue_tasks.empty()) {',
             'if (!running || !queue_tasks.empty() || sd2::bus.kv_work.load()) {')
    t = once(t, 'if (idle_sleep_ms < 0 && next_idle_wait_ms <= 0) {',
             'if (!sd2::bus.enabled && idle_sleep_ms < 0 && next_idle_wait_ms <= 0) {')
    a = '                bool res = condition_tasks.wait_for(lock, std::chrono::milliseconds(wait_ms), [&]{'
    return once(t, a, '''                if(sd2::bus.enabled)wait_ms=std::min<int64_t>(wait_ms,500);
'''+a)
