"""DFlash2 candidate offload. Keep the ordinary and single-row samplers intact."""
from pathlib import Path
from edit import once


def menu(s):
    return once(s, '"Выборка без черновика","PS5LM_SAMPLE2","base verify topk"',
                '"Выборка токенов","PS5LM_SAMPLE2","base verify topk dflash2-verify dflash2-gpu"')


def groups(s):
    return once(s, 'Варианты выборки без спекулятивного декодирования.',
                '«Проверка» и «GPU» работают без черновика. Для DFlash2 начните с проверки.')


def dashboard(s):
    a = '    if(value=="on")return "Вкл";'
    return once(s, a, '''    if(key=="PS5LM_SAMPLE2"){
        if(value=="base")return "Обычная";
        if(value=="verify")return "Проверка";
        if(value=="topk")return "GPU";
        if(value=="dflash2-verify")return "DFlash2 · Проверка";
        if(value=="dflash2-gpu")return "DFlash2 · GPU";
    }
'''+a)


def params(s):
    a = '    bool backend_checks = true;'
    return once(s, a, a+'''
    // Set only on the target request. Never inherited by the draft sampler.
    int dflash244 = 0; // 0 off, 1 CPU with shadow candidates, 2 compact
''')


def server(s):
    a = '    std::vector<int32_t> spec_i_batch;'
    s = once(s, a, a+'''
    int sample_request244 = 0, sample_reason244 = 0;''')
    a = '        // initialize samplers\n        if (task.need_sampling()) {'
    s = once(s, a, '''        slot.sample_request244 = slot.sample_reason244 = 0;
'''+a)
    a = '''            // PS5LM fork: backend sampling with host checks samples one row at a time
            if (spec) {
                task.params.sampling.backend_checks = false;
            }'''
    s = once(s, a, '''            auto & cfg244 = task.params.sampling;
            const int request244 = ps5lm22::is("PS5LM_SAMPLE2","dflash2-verify") ? 1 :
                                   ps5lm22::is("PS5LM_SAMPLE2","dflash2-gpu") ? 2 : 0;
            slot.sample_request244 = request244;
            cfg244.dflash244 = 0;
            if (request244) {
                const bool draft244 = spec && ctx_dft && !ltrial::trial.spine &&
                    !params_base.speculative.has_synth() &&
                    restart2313::single(params_base.speculative.types, COMMON_SPECULATIVE_TYPE_NONE,
                                        COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2) &&
                    llama_model_dflash_variant(llama_get_model(ctx_dft)) == LLAMA_DFLASH_VARIANT_DFLASH2 &&
                    !b2310::options().probe && !b2310::options().suffix;
                const int depth244 = draft244 ? common_speculative_n_max(spec.get()) : 0;
                if (!draft244 || depth244 < 1 || depth244 > 7 || params_base.n_outputs_max_per_seq > 8 ||
                        int(params_base.n_outputs_max_per_seq) < depth244 + 1) {
                    slot.sample_reason244 = 1;
                } else if (slots.size()!=1 || task.type!=SERVER_TASK_TYPE_COMPLETION ||
                           task.params.introspect.enabled || cfg244.n_probs!=0 ||
                           !(cfg244.temp>0) || cfg244.top_k<=0 || cfg244.top_k>1024 || cfg244.mirostat!=0) {
                    slot.sample_reason244 = 2;
                } else {
                    cfg244.dflash244 = request244;
                }
                cfg244.backend_sampling = cfg244.backend_checks = cfg244.dflash244 != 0;
            } else if (spec) {
                cfg244.backend_checks = false;
            }''')
    a = '            if(compact2)use_backend_sampling &= common_sampler_backend_checks(slot.smpl.get());'
    s = once(s, a, a+'''
            if (request244 && !common_sampler_backend_checks(slot.smpl.get())) {
                use_backend_sampling = false; // Never attach a complete chain for speculation.
                if (!slot.sample_reason244) slot.sample_reason244 = 3;
            }''')
    a = '''                llama_set_sampler(ctx_tgt, slot.id, common_sampler_get_backend(slot.smpl.get()));
                if (common_sampler_backend_checks(slot.smpl.get())) {'''
    s = once(s, a, '''                const bool attached244 = llama_set_sampler(ctx_tgt, slot.id, common_sampler_get_backend(slot.smpl.get()));
                if (request244 && !attached244) {
                    slot.sample_reason244 = 4;
                    use_backend_sampling = false;
                } else if (common_sampler_backend_checks(slot.smpl.get())) {''')
    a = '                    b2310::finish(task->id,'
    return once(s, a, '''                    if (sample_request244) {
                        const auto bs = common_sampler_backend_stats_get(smpl.get());
                        const int effective = bs.n_backend || bs.n_verified ? sample_request244 : 0;
                        ps5lm13::log("sample244 task=%d requested=%d effective=%d reason=%d compact=%d fallback=%d "
                                    "forced_rows=%d grammar_rows=%d ties=%d other=%d verified=%d mismatch=%d",
                                    int(task->id),sample_request244,effective,sample_reason244,
                                    bs.n_backend,bs.n_host,bs.n_host_forced,bs.n_host_grammar,
                                    bs.n_host_tie,bs.n_host_other,bs.n_verified,bs.n_differed);
                    }
'''+a)


def context(s):
    # An attached chain may have been scheduled on the CPU. Invalidate its
    # compact result before output_reorder() rather than claiming a GPU row.
    a = '            copy_tensor_async_rows(res->t_candidates,     sampling.candidates, stride, n_outputs_prev, sched.get(), &sampling.candidates_count);'
    return '#include <cstdlib>\n#include <cstring>\n'+once(s, a, a+'''
            if (on_demand && !sampling.on_demand.empty()) {
                const char * mode = std::getenv("PS5LM_SAMPLE2");
                if (mode && (!std::strcmp(mode, "dflash2-verify") || !std::strcmp(mode, "dflash2-gpu"))) {
                    auto gpu244 = [&](ggml_tensor * t) {
                        if (!t) return false;
                        auto * backend = ggml_backend_sched_get_tensor_backend(sched.get(), t);
                        auto * dev = backend ? ggml_backend_get_device(backend) : nullptr;
                        if (!dev) return false;
                        const auto type = ggml_backend_dev_type(dev);
                        return type == GGML_BACKEND_DEVICE_TYPE_GPU || type == GGML_BACKEND_DEVICE_TYPE_IGPU;
                    };
                    for (size_t r = 0; r < (size_t)n_outputs; ++r) {
                        if (r >= res->t_candidates.size() || r >= res->t_sampled_logits.size() ||
                                !gpu244(res->t_candidates[r]) || !gpu244(res->t_sampled_logits[r])) {
                            sampling.logits_count[n_outputs_prev+r] = 0;
                            sampling.candidates_count[n_outputs_prev+r] = 0;
                        }
                    }
                }
            }''')


def sampler(s):
    a = '    std::vector<float> dev_sorted;'
    s = once(s, a, a+'\n    std::vector<llama_token> dev_ids244;')
    # A target without a grammar or a budget also needs the candidate-only chain.
    s = once(s, 'if ((grmr || rbudget) && params.backend_sampling) {',
             'if ((grmr || rbudget || params.dflash244) && params.backend_sampling) {')
    a = '    if (grmr && params.backend_sampling && !dev) {'
    s = once(s, a, '''    if (params.dflash244 && !dev) {
        params.backend_sampling = false;
        params.dflash244 = 0;
    }

'''+a)
    a = '        const float * logits = llama_get_logits_on_demand_ith(ctx, idx);'
    s = once(s, a, a+'''
        if (!logits && params.dflash244) {
            throw std::runtime_error("DFlash2: missing target logits for verification row");
        }''')
    a = '    void set_logits(struct llama_context * ctx, int idx) {'
    s = once(s, a, a+'''
        // Includes any grammar resample: raw logits, never a partial vocabulary.
        if (params.dflash244 && dev) {
            set_logits_full(ctx, idx);
            return;
        }''')
    a = 'llama_token common_sampler_sample(struct common_sampler * gsmpl, struct llama_context * ctx, int idx, bool grammar_first) {'
    helpers = Path(__file__).with_name('sampling244.inc').read_text()
    s = once(s, a, helpers+'\n'+a)
    s = once(s, '''    if (gsmpl->dev) {
        return common_sampler_sample_checked''', '''    if (gsmpl->dev && !gsmpl->params.dflash244) {
        return common_sampler_sample_checked''')
    a = '        id = llama_get_sampled_token_ith(ctx, idx);'
    s = once(s, a, '        if (!gsmpl->params.dflash244) id = llama_get_sampled_token_ith(ctx, idx);')
    a = '    gsmpl->set_logits(ctx, idx);\n    if(bench2::live.scope.trace'
    s = once(s, a, '''    dflash_row244 check244;
    if (gsmpl->params.dflash244 && gsmpl->dev) {
        check244.prepare(gsmpl, ctx, idx);
    } else {
        gsmpl->set_logits(ctx, idx);
    }
    if(bench2::live.scope.trace''')
    a = '    if (exit2311::batch.target==gsmpl) exit2311::batch.selected(cur_p);'
    # Keep the existing budget and exit observers on the authoritative chain only.
    head, body = s.split('    dflash_row244 check244;')
    body = once(body, a, '    check244.compare(gsmpl);\n'+a)
    return '#include <memory>\n#include <stdexcept>\n'+head+'    dflash_row244 check244;'+body
