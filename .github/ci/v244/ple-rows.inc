        GGML_ASSERT(row_size && row_size <= SIZE_MAX/ple244::slots);
        GGML_ASSERT(ple->ne[1]>0 && uint64_t(ple->ne[1]) <= (UINT64_MAX-offs)/row_size);
        GGML_ASSERT(idx.size() <= SIZE_MAX/row_size && idx.size() <= INT32_MAX);
        GGML_ASSERT(ggml_nbytes(table_rows) == idx.size()*row_size);
        table_data.resize(idx.size()*row_size);

        auto & cache244 = model.ple_cache244;
        std::lock_guard<std::mutex> guard244(cache244.lock);
        const bool swift244 = file==1 && row_size==ple244::swift_width &&
                ple->ne[1]==int64_t(ple244::swift_rows);
        static const bool keep244 = ps5lm22::is("PS5LM_ROWS236","keep") ||
                                    ps5lm22::is("PS5LM_ROWS236","keep-mask");
        const auto policy244 = swift244 && keep244 ? ple244::Policy::keep :
                block236::opt().ways ? ple244::Policy::two : ple244::Policy::direct;
        cache244.ensure(ple, row_size, file, offs, policy244);

        const int phase244 = ps5lm22::index();
        auto * counts244 = swift244 && b2310::work.obs.on && b2310::active() ?
                &b2310::work.obs.ple[phase244>=1 && phase244<=4 ? phase244 : 0] : nullptr;
        const bool early244 = swift244 && hybrid244 && phase244==1 &&
                ubatch->token && !ubatch->is_mixed() && ubatch->n_seqs==1;
        block236::Rows rows236;
        table_reqs.clear();
        table_reqs.reserve(idx.size());
        misses244.clear();
        misses244.reserve(idx.size());
        for (size_t i=0; i<idx.size(); ++i) {
            const int32_t key = idx[i];
            GGML_ASSERT(key>=0 && key<ple->ne[1]);
            const size_t slot = cache244.locate(key, false);
            auto * dst = table_data.data() + i*row_size;
            // The input IDs are consumed here. Use their local scratch to
            // stage hit slots until the read starts. No key is published yet.
            idx[i]=early244 ? -1 : int32_t(i);
            if (cache244.keys[slot]==key) {
                if (early244) idx[i]=int32_t(slot);
                else std::memcpy(dst, cache244.data.data() + slot*row_size, row_size);
            } else if (rows236.unique(key, i)) {
                if (cache244.keys[slot]>=0) ++block236::stats().collisions;
                table_reqs.push_back({file, offs+uint64_t(key)*row_size, row_size, dst});
                misses244.emplace_back(i, key);
            }
        }
        const auto prepare244 = [&]() {
            if (early244) {
                for (size_t i=0; i<idx.size(); ++i) {
                    if (idx[i]>=0) {
                        std::memcpy(table_data.data()+i*row_size,
                                    cache244.data.data()+size_t(idx[i])*row_size, row_size);
                    }
                    idx[i]=int32_t(i);
                }
            }
            if (hybrid244) hybrid244->set_input(ubatch);
        };

        // All destinations, including the duplicate map, are stable until finish.
        // Never start the next token/experts read with an unfinished APR operation.
        const bool overlap244 = early244 && !table_reqs.empty();
        if (!overlap244) prepare244();
        if (!table_reqs.empty()) {
            try {
                if (overlap244) {
                    model.read_ranges_begin(table_reqs.data(), table_reqs.size());
                    const auto begin244 = counts244 ? ps5lm13::us() : 0;
                    try {
                        prepare244();
                    } catch (...) {
                        model.read_ranges_finish();
                        throw;
                    }
                    const auto end244 = counts244 ? ps5lm13::us() : 0;
                    model.read_ranges_finish(); // return value denotes a callback, not success
                    if (counts244) {
                        ++counts244->paired;
                        counts244->work_us += end244 - begin244;
                        counts244->finish_us += ps5lm13::us() - end244;
                    }
                } else {
                    model.read_ranges(table_reqs.data(), table_reqs.size());
                }
            } catch (const std::exception & err) {
                GGML_ABORT("failed to read the rows of %s from the model file (--moe-stream): %s", ple->name, err.what());
            }
            rows236.restore(table_data.data(), row_size);
        }

        // Trace unique misses before filling, so collisions in this batch cannot
        // turn a first access into a reported reread. No raw IDs leave this model.
        auto * history244 = counts244 && block236::opt().rows ? &cache244.history : nullptr;
        if (counts244) {
            ++counts244->batches;
            counts244->rows += idx.size();
            counts244->hits += idx.size()-misses244.size()-rows236.scatter.size();
            counts244->dedup += rows236.scatter.size();
            counts244->loads += misses244.size();
            if (history244 && !misses244.empty()) {
                const auto t244=ps5lm13::us();
                history244->start(ps5lm23::epoch());
                history244->observe(misses244, offs, *counts244);
                counts244->sample_us += ps5lm13::us()-t244;
            }
        }
        for (const auto & [i, key] : misses244) {
            // Earlier insertions in this gather can change the victim.
            const size_t slot = cache244.locate(key, true);
            const int32_t victim = cache244.keys[slot];
            if (counts244 && victim>=0 && victim!=key) {
                ++counts244->evictions;
                if (history244) history244->tag(victim, true, *counts244);
            }
            std::memcpy(cache244.data.data()+slot*row_size, table_data.data()+i*row_size, row_size);
            cache244.keys[slot]=key;
        }
