"""A-only changes, applied to the pinned post-0138 tree."""
from pathlib import Path
from lora.overlay import sub
here=Path(__file__).resolve().parent

def after(s,a,b):return sub(s,a,a+'\n'+b)

def block(s):
    s=sub(s,'struct Work {',(here/'experts/tail.inc').read_text()+(here/'observe.inc').read_text()+'''
struct Work {
    Obs244 obs;
''')
    s=after(s,'inline void begin(){work={};work.id=ps5lm23::epoch();',
            '    if(ltrial::trial.spine)ltrial::spine_stats={};\n    work.obs.on=is("PS5LM_TRACE236","sample");')
    s='#include "ps5lm-lora1.hpp"\n#include "ps5lm-ple244.hpp"\n'+s
    return after(s,'w.v24.report(task);','''    w.obs.report(task);
    if(ltrial::trial.spine){
        const auto &d=ltrial::spine_stats;
        log("spine244 task=%d rounds=%u offered=%u commits=%u kept=%u first=%u partial=%u full=%u skips=%u failed=%u draft_us=%llu",
            task,d.rounds,d.offered,d.commits,d.kept,d.first,d.partial,d.full,d.skips,d.failed,d.us);
    }
    if(ltrial::trial.test)
        log("coverage244 task=%d profile=%s expected=%d observed=%d",task,ltrial::selected.c_str(),
            ltrial::coverage.expected(),ltrial::coverage.count());''')

def context(s):
    call='const auto * res = process_ubatch(ubatch, ctx_type_to_graph_type(cparams.ctx_type), mctx.get(), status);'
    return sub(s,call,'''const auto stamp244=b2310::work.obs.on&&b2310::active()?b2310::us():0;
        '''+call+'''
        if(stamp244){
            const auto finish244=b2310::us();
            b2310::work.obs.micro(model.arch==LLM_ARCH_DFLASH,ubatch.n_tokens,
                 n_outputs,finish244-stamp244,res!=nullptr);
            b2310::work.obs.span(b2310::Obs244::host,stamp244,finish244);
        }''')

def server(s):
    s=after(s,'b2310::begin();',
            '            if(b2310::work.obs.on)b2310::work.obs.entered=slot.task->entered2311;\n            ')
    marker='ps5lm13::log("restore task=%d n=%zu ok=%d reason=%s ms=%llu",slot.task->id,'
    s=sub(s,marker,'''if(b2310::work.obs.on && b2310::active() && ps5lm23::request.task==slot.task->id)
                                                b2310::work.obs.span(b2310::Obs244::system_load,before13,ps5lm13::us());
                                            '''+marker)
    # Capture only the target invocation in process_batch. Exclude queueing
    # and expensive serialization outside the measured synchronization.
    pos=s.index('const bool verifying13=')
    a='llama_synchronize(ctx_tgt);'
    i=s.index(a,pos)
    if i>s.index('window13.target+=dt13;',pos):raise ValueError('target synchronization site moved')
    s=s[:i]+'''const auto sync244=trace244?ps5lm13::us():0;
                    llama_synchronize(ctx_tgt);
                    if(sync244){
                        const auto finish244=ps5lm13::us();
                        wait244=finish244-sync244;
                        b2310::work.obs.span(b2310::Obs244::sync_host,sync244,finish244);
                    }'''+s[i+len(a):]
    s=after(s,'const bool verifying13=paired12() && batch.slot_batched && !batch.slot_batched->spec_draft.empty();','''            const bool trace244=b2310::work.obs.on&&b2310::active();
            uint64_t wait244=0;''')
    s=after(s,'window13.target+=dt13;','''                if(trace244){
                    auto &o=b2310::work.obs;++o.target;o.decode+=dt13;
                    if(batch.slot_batched->spec_is_replay)o.replay+=dt13;
                    else if(verifying13)o.verify+=dt13;
                    if(has_output && ret==0){++o.syncs;o.sync+=wait244;}
                }''')
    a='b2310::work.v24.accept(n_draft,accepted.size(),n_rollback,b2310::work.v24.verify_clock,b2310::work.stateB);'
    return sub(s,a,'''if(b2310::work.obs.on){
                            auto &v=b2310::work.v24;
                            if(v.verify_clock>=v.prev_verify)
                                b2310::work.obs.round(n_draft,accepted.size(),v.verify_clock-v.prev_verify);
                        }
                        '''+a)

def moe(s):
    s='#include <array>\n#include "ps5lm-lora1.hpp"\n#include "ps5lm-block2.h"\n'+s
    s=sub(s,'    struct Slot236 {',(here/'cache.inc').read_text()+'\n    struct Slot236 {')
    s=after(s,'if(phase236!=phase || epoch236!=epoch){','''            if(!recent244.empty()){
                if(epoch236!=epoch){
                    std::fill(recent244.begin(),recent244.end(),Entry244{});
                    tick244=0;
                }
                for(auto &p:pred244)p.fill(-1);
            }''')
    s=after(s,'phase_change236(il,n_tokens);','        observe244(il);')
    s=after(s,'const int original=victim(il);','        if(lr244())return select244(il,original);')
    s=after(s,'if(x.key>=0)--resident236[key_layer(x.key)];','''        if(x.key>=0&&b2310::work.obs.on&&b2310::active())++b2310::work.obs.group(phase236).evict;''')
    s=after(s,'x.projection=uint8_t(mask);x.pending=false;','''            if(current&&b2310::work.obs.on&&b2310::active()){
                auto &m=b2310::work.obs.group(phase236);
                ++m.published;if(!x.projection)++m.invalid;
                m.gen=std::max(m.gen,static_cast<ps5lm13::U>(x.generation));
            }''')
    s=after(s,'delays236[il]=wait;','''        if(b2310::work.obs.on&&b2310::active()){
            auto &m=b2310::work.obs.group(phase236);m.wait+=wait;
            if(wait>m.peak)m.peak=wait;
        }''')
    return after(s,'if(misses.empty())++diag236.hot;else if(n_hit)++diag236.partial;else ++diag236.cold;',
        '''        if(b2310::work.obs.on&&b2310::active()){
            auto &m=b2310::work.obs.group(phase236);
            m.miss+=misses.size();m.bytes+=bytes236*misses.size();
        }''')

def model(s):
    s='#include "ps5lm-lora1.hpp"\n#include "ps5lm-block2.h"\n'+s
    s=sub(s,'if(next<0){++s236.busy;return;}','''if(next<0){
            if(b2310::work.obs.on&&b2310::active())++b2310::work.obs.busy;
            ++s236.busy;return;
        }''')
    # Demand reads and their bank ownership are never gated by this cap.
    s=after(s,'size_t cap236=pf_banks[next].mem_size;','''            static const size_t cap244=ps5lm22::is("PS5LM_APR236","budget1")?(1u<<20):
                ps5lm22::is("PS5LM_APR236","budget2")?(2u<<20):0;
            if(cap244){
                const size_t limit244=cap244;
                cap236=std::min(cap236,limit244);
            }''')
    s=after(s,'if(!plan236.add(range,cap236)){','''                    if(b2310::work.obs.on&&b2310::active())++b2310::work.obs.skip;''')
    s=after(s,'bk.owner236.take(block236::active,id);s236.sent+=used;','''            if(b2310::work.obs.on&&b2310::active()){
                auto &a=b2310::work.obs;a.issued+=used;if(a.bankPeak<used)a.bankPeak=used;
            }''')
    s=after(s,'if(waited_final[m.bank])++metric.pending;else ++metric.ready;','''                if(b2310::work.obs.on&&b2310::active()){
                    auto &a=b2310::work.obs;
                    (waited_final[m.bank]?a.waitBytes:a.readyBytes)+=r.size;
                }''')
    s=after(s,'active236[bank]=out_id;tokens236[bank]=owner.generation;',
            '            if(b2310::work.obs.on&&b2310::active())++b2310::work.obs.banks;')
    s=after(s,'const bool valid236=o236.finish(tokens236[cur_bank],w_ids[cur_bank],rc==0);',
            '                    if(!valid236&&b2310::work.obs.on&&b2310::active())++b2310::work.obs.failed;')
    return after(s,'owners236[cur_bank].release();',
                 '                if(b2310::work.obs.on&&b2310::active())++b2310::work.obs.released;')

def graph(s):
    # One application per distinct adapter and target tensor, even if a
    # graph gets rebuilt for many different decode widths.
    a='llama_adapter_lora_weight * lw = lora.first->get_weight(w);'
    if s.count(a)!=2:raise ValueError('review LoRA matrix paths')
    return s.replace(a,a+'''
        if(lw && ltrial::trial.test)
            ltrial::coverage.note(lora.first,w->name,lora.second);''')

def phase(s):
    a='const auto &s=meter[i];'
    return after(s,a,'''            if(opt().trace && (s.count||s.id_B||s.sent||s.busy||s.skipped))
                ps5lm13::log("wait244 task=%d phase=%d id_B=%llu id_us=%llu sync_us=%llu copy_us=%llu exposed_us=%llu submitted_B=%llu hit_B=%llu busy=%llu cap=%llu duplicate=%llu",
                    ps5lm23::request.task,i,s.id_B,s.id_us,s.id_sync_us,s.id_copy_us,s.exposure,
                    s.sent,s.hits,s.busy,s.skipped,s.duplicate);''')

def slot(s):
    # An empty prompt does not imply that a previous task exists. Publish only
    # counts, even on the first GET /slots after a restore. Recheck the guard
    # on the scheduler thread, after any deferral, before discarding trial KV.
    a='    json to_json(bool only_metrics = false) const {'
    s=sub(s,a,'''    uint64_t slot_change244 = 0;
    std::string slot_guard244() const {
        return std::to_string(ps5lm13::stats().run) + ":" +
               std::to_string(task_prev ? int64_t(task_prev->id) : int64_t(-1)) + ":" +
               std::to_string(prompt.tokens.size()) + ":" +
               std::to_string(prompt.checkpoints.size()) + ":" +
               std::to_string(slot_change244);
    }

'''+a)
    s=after(s,'const auto & ptask = task ? task : task_prev;','''        if (!is_processing()) {
            res["guard244"] = slot_guard244();
            res["n_prompt_tokens"] = int32_t(prompt.tokens.size());
            res["ps5lm_chat_tokens"] = view17.chat;
        }''')
    s=after(s,'server_task task(SERVER_TASK_TYPE_SLOT_ERASE);','''        if (!req.body.empty()) {
            const auto args244 = json::parse(req.body);
            if (args244.contains("guard244")) {
                const auto & g = args244.at("guard244");
                if (!g.is_string() || g.get<std::string>().empty()) {
                    res->error(format_error_response("Missing slot guard", ERROR_TYPE_INVALID_REQUEST));
                    return res;
                }
                task.slot_action.filename = g.get<std::string>();
            }
        }''')
    a='const size_t n_erased = slot->prompt.tokens.size();'
    s=sub(s,a,'''if (!task.slot_action.filename.empty() &&
                            task.slot_action.filename != slot->slot_guard244()) {
                        send_error(task, "Slot changed since inspection", ERROR_TYPE_INVALID_REQUEST);
                        break;
                    }
                    ++slot->slot_change244;
                    '''+a)
    a='case SERVER_TASK_TYPE_SLOT_RESTORE:'
    i=s.index(a)
    j=s.index('case SERVER_TASK_TYPE_SLOT_ERASE:',i)
    restore=after(s[i:j],'std::string filepath = task.slot_action.filepath;',
                   '''                    ++slot->slot_change244;
                    slot->view17 = {};''')
    restore=after(restore,'res->n_tokens = slot->prompt.tokens.size();','''                    slot->view17.chat = uint32_t(slot->prompt.tokens.size());
                    slot->task_prev.reset();''')
    k=s.index('auto res = std::make_unique<server_task_result_slot_erase>();',j)
    erase=after(s[j:k],'if (slot->is_processing()) {','''                        if (!task.slot_action.filename.empty()) {
                            send_error(task, "Busy slot", ERROR_TYPE_INVALID_REQUEST);
                            break;
                        }''')
    erase=after(erase,'slot->prompt_clear();','''                    slot->view17 = {};
                    slot->task_prev.reset();''')
    s=s[:i]+restore+erase+s[k:]
    # Reserve the actual temporary slot file privately before llama.cpp opens it.
    # A failed exclusive open must not remove an existing part.
    a='const ps5lm_ssd::SlotWrite staged11(filepath);'
    s=after(s,a,'''                    if(ltrial::trial.test && !staged11.reserve244()) {
                        send_error(task,"Unable to reserve private slot file",ERROR_TYPE_SERVER);
                        break;
                    }''')
    return s

def vulkan(s):
    """Backport the aborted-recording fixes in PS5LM #162 (0049).

    Our tree already records rejection counters. Clear the flag after those
    counters and the diagnostic, before releasing the abandoned context.
    """
    aborted=s.index('if (!ok || ctx->prerec_aborted) {')
    logged=s.index('PS5LM Vulkan: prerecord discarded',aborted)
    cleanup=s.index('ctx->compute_ctx.reset();',logged)
    start=s.index('static enum ggml_status ggml_backend_vk_graph_compute(ggml_backend_t backend, ggml_cgraph * cgraph) {')
    if not aborted < logged < cleanup < start:
        raise ValueError('unexpected graph cleanup order')
    ctx='ggml_backend_vk_context * ctx = (ggml_backend_vk_context *)backend->context;'
    begin=s.index(ctx,start)+len(ctx)
    if begin > start+512:
        raise ValueError('unexpected graph entry')
    s=s[:begin]+"""
    ctx->prerec_recording = false;
    ctx->prerec_aborted = false;"""+s[begin:]
    return s[:cleanup]+'ctx->prerec_aborted = false;\n        '+s[cleanup:]

def skip_expert(s):
    """#162/0049 for Swift FP-input IQ shaders. Lane-uniform ID comes from
    WorkGroupID.y. Keep the IQ table initialization and partial-row guards.
    The shared reducer already forces zero *after* bias/scale on ID -1.
    """
    if 'if (expert_skip)' in s:
        raise ValueError('unexpected existing expert mask')
    return after(s,'    get_offsets(a_offset, b_offset, d_offset);',"""
#ifdef MUL_MAT_ID
    if (expert_skip) {
        if (gl_LocalInvocationIndex == 0u) {
            for (uint col = 0u; col < NUM_COLS; ++col) {
                const uint base244 = d_offset + col * p.batch_stride_d + first_row;
                for (uint row = 0u; row < num_rows; ++row) {
                    data_d[base244 + row] = D_TYPE(0);
                }
            }
        }
        return;
    }
#endif""")
