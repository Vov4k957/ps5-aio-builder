        // PS5LM d3dadc6: compare the resolved profile with available memory once.
        // This estimate is not an admission check and never changes argv or the cache key.
        const auto log_stream_budget244 = [&]() {
            const auto & m = models.pkg.model;
            if (!models.pkg.error.empty() || !m.packed_main244 || !m.ok || !m.n_expert ||
                    boot11.value("--moe-stream") != "on") return;

            const int ctx = boot11.number("-c", 0);
            const int ub = std::min(boot11.number("-ub", 0), boot11.number("-b", 0));
            const int moe = boot11.number("--moe-cache-mib", 0);
            const auto elem = [](const std::string & type) -> double {
                if (type == "q8_0") return 34.0 / 32;
                if (type == "q4_0") return 18.0 / 32;
                if (type == "f16") return 2.0;
                return 0;
            };
            const double k = elem(boot11.value("-ctk")), v = elem(boot11.value("-ctv"));
            const auto layers = m.n_kv_layers();
            if (ctx <= 0 || ub <= 0 || moe <= 0 || !k || !v || !layers || !m.n_head_kv ||
                    !m.key_length || !m.value_length || m.n_swa_layers > layers ||
                    boot11.number("-np", 0) != 1 || boot11.value("LLAMA_STREAM_ROWS") != "1" ||
                    boot11.value("LLAMA_STREAM_TOK_EMBD") != "1" || !ltrial::valid(boot11.weights244) ||
                    models.budget_gib <= 0) {
                ps5lm13::log("budget244 estimate=unavailable");
                return;
            }

            constexpr double mib = 1048576.0;
            const double window = std::min<uint64_t>(ctx, (uint64_t(m.swa_window) + ub + 255) / 256 * 256);
            const double rows = double(layers - m.n_swa_layers) * ctx + m.n_swa_layers * window;
            const double kv = rows * m.n_head_kv * (m.key_length * k + m.value_length * v) / mib;
            const double index_rows = m.pool_ratio244 > 1 ? 4096.0 + ctx / m.pool_ratio244 + 1 + 512 : double(ctx);
            const double index = index_rows * layers * m.index_dim244 * k / mib;
            const double state = m.state_bytes / mib;
            const double scratch = bytes18 / mib;
            const double ff = m.active_ff244 > 0 ? m.active_ff244 : 16384.0;
            const double compute = 768 + (std::max(0, ub - 64) * ff * 38 + m.bias_bytes * ctx * ub) / mib;
            const double vision = boot11.value("--mmproj") == "on" ? m.mmproj_bytes / mib + 768 : 0;
            // Keep the upstream resident-weight estimate distinct from the MoE cache.
            // File sizes approximate module weights. LoRA strength does not scale their allocation.
            double adapters = 0, draft = 0;
            for (size_t i = 0; i < ltrial::modules.size(); ++i) {
                if (!ltrial::get(boot11.weights244, i)) continue;
                const auto & module = ltrial::modules[i];
                if (!module.draft) adapters += module.bytes / mib;
                else if (boot11.value("--spec-type") == "draft-dflash2") draft += module.bytes / mib;
            }
            constexpr double resident = 1.6 * 1024, transient = 512;
            const double total = resident + moe + kv + index + state + scratch + compute + vision +
                                 draft + adapters + transient;
            const double budget = models.budget_gib * 1024;
            ps5lm13::log("budget244 estimate=swift_mib ctx=%d ub=%d moe=%d kv=%.1f index=%.1f state=%.1f "
                         "scratch=%.1f compute=%.1f resident=%.1f vision=%.1f draft_file=%.1f lora_files=%.1f "
                         "transient=%.1f total=%.1f budget=%.1f remaining=%.1f",
                         ctx, ub, moe, kv, index, state, scratch, compute, resident, vision, draft, adapters,
                         transient, total, budget, budget - total);
        };
        log_stream_budget244();
