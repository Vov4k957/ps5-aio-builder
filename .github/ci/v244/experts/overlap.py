"""Long Swift prefill. Keep graph and APR split ownership in the same 0139 patch."""
from .overlay import once


def graph(s):
    # No trial flag is cleared. Other tap experiments keep conservative kernels.
    anchor = 'const bool iq236=arch==LLM_ARCH_QWEN4EXP && !ltrial::trial.test && loras->empty()'
    s = once(s, anchor, '''const auto &trial244=ltrial::trial;
    const bool packed244=expert244::integrated && n_tokens==256 &&
        !trial244.spine && !trial244.mean && !trial244.separate && trial244.adapters.empty() &&
        !ltrial::selected.empty() && ltrial::selected.front()=='0' &&
        (trial244.draft_sha.empty() || (trial244.tap_mode=="auto" &&
         (trial244.draft_sha=="a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d" ||
          trial244.draft_sha=="0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5")));
    const bool iq236=arch==LLM_ARCH_QWEN4EXP && (!trial244.test || packed244) && loras->empty()''')
    a = 'const bool allow_overlap = ((n_tokens <= 8 || extended236)'
    s = once(s, a, '''const bool shared244=packed244 && iq236 && block236::opt().overlap &&
        !block236::opt().slice && overlap_extra_fn!=nullptr;
    const bool allow_overlap = ((n_tokens <= 8 || extended236 || shared244)''')
    # build_lookup has already expanded the first get_rows. Keep it even
    # though only the second slot map feeds the (single) full-width FFN.
    a = 'ggml_tensor * hit_exp = build_experts(cur, selected_experts, cache.slots, true);'
    return once(s, a, '''if(shared244){
            ggml_build_forward_expand(gf,cache.slots);
            auto *extra244=overlap_extra_fn(overlap_extra_ud);
            GGML_ASSERT(extra244);
            ggml_build_forward_expand(gf,extra244);
            auto *all244=moe_cache->build_lookup_miss(*this,cache);
            auto *routed244=build_experts(cur,selected_experts,all244,true);
            auto *total244=ggml_add(ctx0,reduce_weighted(routed244),extra244);
            if(overlap_extra_fused)*overlap_extra_fused=true;
            cb(total244,"ffn_moe_out",il);
            ggml_build_forward_expand(gf,total244);
            return total244;
        }
        '''+a)


def moe(s):
    # Extract the already patched predictor, including at244 and the budget
    # policy. Both paths update the same history exactly once per layer.
    start = s.index('if (n_tok > pf_max_ntok) {', s.index('// Async APR speculative prefetch for the next streamed layer'))
    lo = s.index('pf_prev_il = -1;', start)
    hi = s.index('} else if (prefetch_k > 0 && n_tok >= 1', lo)
    body = s[lo:hi].rstrip()
    if body.count('model.prefetch_ranges(')!=1 or '.at244(' not in body or 'pf_prefill_freq' not in body:
        raise ValueError('review long prefill predictor')
    s = s[:lo]+'prefill244(n_tok,cur_idx);\n            '+s[hi:]
    a = '// Phase-2 decode overlap: DO NOT synchronize GPU!'
    s = once(s, a, '''auto prefill244=[&](int64_t n_tok,int32_t cur_idx){
                '''+body+'''
        };
        '''+a)
    s = once(s, 'struct overlap_pending {', '''struct overlap_pending {
        int64_t rows244=0;
        bool shared244=false;''')
    a = 'ovl.used_shadow_pf = used_shadow_pf;'
    s = once(s, a, a+'''
            ovl.rows244=nt13;
            ovl.shared244=expert244::integrated && nt13==256 && !block236::opt().slice;''')
    # This runs after read_ranges_finish releases pending_async. It also
    # runs on hot layers, where read_ranges_begin/finish were not needed.
    a = 'g.lru.publish236(il,ovl.has_reqs?ggml_time_us()-t_fin0:0,l.experts.size());'
    s = once(s, a, a+'''
                if(ovl.rows244>pf_max_ntok && ovl.rows244>=32 && !ovl.used_shadow_pf &&
                   model.has_apr() && !pf_layer_idx.empty() && (prefetch_k>0 || pf_prefill_k>0)){
                    prefill244(ovl.rows244,pf_layer_idx[il]);
                    if(b2310::work.obs.on && b2310::active())++b2310::work.obs.ffn_prefill;
                }''')
    # Unlike the masked second pass, a shared-only first pass has not
    # calculated any routed output. Publish all hits AND all fills.
    a = 'if (dst_host != nullptr) {\n                    std::memset(dst_host, 0xff, ggml_nbytes(dst));'
    s = once(s,a,'''if(ovl.shared244){
                    if(dst_host)std::memcpy(dst_host,l.slot_map->data,ggml_nbytes(dst));
                    else ggml_backend_tensor_set_async(backend,dst,l.slot_map->data,0,ggml_nbytes(dst));
                }else '''+a)
    a = 'ovl.active = false;\n            return true;'
    s = once(s,a,'''if(ovl.rows244==256 && b2310::work.obs.on && b2310::active()){
                auto &ob=b2310::work.obs;
                if(ovl.shared244)++ob.ffn_shared;else ++ob.ffn_both;
            }
            '''+a)
    a = 'const int64_t nt13=sel->src[0]->ne[1];'
    return once(s,a,a+'''
        if(nt13==256 && b2310::work.obs.on && b2310::active()){
            auto &ob=b2310::work.obs;
            ++ob.ffn_total;
            if(kind==1)++ob.ffn_begin;
        }''')
