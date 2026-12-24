// DFlash2 asks for rows by the original batch index in acceptance order.
// Never accept, draw from the rejection RNG, or advance the draft here.
struct dflash_row244 {
    llama_token_data_array shadow = { nullptr, 0, -1, false };
    bool raw_equal = false;

    void prepare(common_sampler * s, llama_context * ctx, int idx) {
        auto & stats = s->dev_stats;
        bool tie = false;
        if (s->rbudget && common_reasoning_budget_get_state(s->rbudget) == REASONING_BUDGET_FORCING) {
            ++stats.n_host_forced;
        } else if (grammar_should_apply(s) && !llama_sampler_grammar_is_idle(s->grmr)) {
            ++stats.n_host_grammar;
        } else if (!s->set_candidates(ctx, idx, tie)) {
            // set_candidates checks both counts and all K+1 scores, including
            // the first discarded candidate. Equal scores can change ordering.
            if (tie) ++stats.n_host_tie;
            else ++stats.n_host_other;
        } else {
            const int n = llama_vocab_n_tokens(llama_model_get_vocab(llama_get_model(ctx)));
            auto & ids = s->dev_ids244;
            ids.clear();
            for (const auto & c : s->cur) ids.push_back(c.id);
            std::sort(ids.begin(), ids.end());
            if (ids.front() < 0 || ids.back() >= n || std::adjacent_find(ids.begin(), ids.end()) != ids.end()) {
                ++stats.n_host_other;
            } else if (s->params.dflash244 == 2) {
                ++stats.n_backend;
                return; // only input reduction; the normal chain still runs once
            } else {
                // Keep the live sampler on the full CPU row, including on a
                // mismatch. The private chain has its own copied RNG state.
                s->dev_keep = s->cur;
                s->set_logits_full(ctx, idx);
                raw_equal = true;
                for (const auto & c : s->dev_keep) {
                    if (s->cur[c.id].logit != c.logit) raw_equal = false;
                }
                // Exactly K scores must exceed the extra candidate. This also
                // detects a missing higher-scoring id outside the returned set.
                const float cutoff = s->dev_sorted.front();
                const auto above = std::count_if(s->cur.begin(), s->cur.end(),
                    [cutoff](const llama_token_data & c) { return c.logit > cutoff; });
                raw_equal = raw_equal && above == s->dev_k - 1;
                std::unique_ptr<llama_sampler, decltype(&llama_sampler_free)> copy(
                    llama_sampler_clone(s->chain), &llama_sampler_free);
                if (!copy) {
                    ++stats.n_host;
                    ++stats.n_host_other;
                    return;
                }
                shadow = { s->dev_keep.data(), s->dev_keep.size(), -1, false };
                llama_sampler_apply(copy.get(), &shadow);
                // A sampler may shift its data pointer. Keep a stable copy
                // when its result isn't based at the start of our scratch row.
                if (shadow.data != s->dev_keep.data()) {
                    std::vector<llama_token_data> result(shadow.data, shadow.data + shadow.size);
                    s->dev_keep.swap(result);
                    shadow.data = s->dev_keep.data();
                }
                return;
            }
        }
        ++stats.n_host;
        s->set_logits_full(ctx, idx);
    }

    void compare(common_sampler * s) const {
        if (!shadow.data) return;
        ++s->dev_stats.n_verified;
        const auto & cpu = s->cur_p;
        bool equal = raw_equal && cpu.size == shadow.size && cpu.selected >= 0 &&
                     cpu.selected == shadow.selected && cpu.sorted == shadow.sorted;
        // Rejection uses the entire filtered distribution, not just its winner.
        for (size_t i = 0; equal && i < cpu.size; ++i) {
            const auto & a = cpu.data[i];
            const auto & b = shadow.data[i];
            equal = a.id == b.id && a.logit == b.logit && a.p == b.p;
        }
        if (!equal) ++s->dev_stats.n_differed;
    }
};
