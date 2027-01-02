"""Adapt PS5LM v0.13.0 F30 and F21 to the paired and isolated caches."""
from edit import once


def check_framing(s):
    # The early size estimate relies on the two serializers sharing a body.
    # Fail at patch generation if an updated engine changes either header.
    start = s.index('size_t llama_context::state_seq_get_size(')
    measure = s[start:s.index('return state_seq_write_data(io, seq_id, flags);', start)]
    start = s.index('size_t llama_context::state_seq_save_stream_buf(')
    stream = s[start:s.index('state_seq_write_data(io, seq_id, 0);', start)]
    if ('static constexpr uint32_t io_magic' not in s or
            measure.count('io.write(') != 2 or
            'io.write(&io_magic, sizeof(io_magic));' not in measure or
            'io.write(&seq_id, sizeof(seq_id));' not in measure or
            'if (n_token_count > 0)' not in stream or
            stream.split('if (n_token_count > 0)')[0].count('io.write(') != 3 or
            'const uint32_t magic' not in stream or 'const uint32_t version' not in stream or
            'const uint32_t n_tok' not in stream):
        raise ValueError('review the system cache stream size calculation')


def idle(s):
    # Report a successful lookup separately from the final token reuse event.
    a = 'slot.lookup244 = ok && prompt_cache->snapshot244 ? task.id : -1;'
    s = once(s, a, a + '''
        if (ok && prompt_cache->snapshot244) {
            ps5lm13::log("snapshot244 task=%d manifest=%d", task.id, int(prompt_cache->from_manifest244));
        }''')
    # Reuse the server's existing idle callback and its nearest deadline.
    a = '        return min_rem_ms;'
    return once(s, a, '''        if (queue_tasks.is_running() && !queue_tasks.has_pending_urgent_task()) {
            const int64_t delay244 = prompt_cache->publish_idle244();
            if (delay244 > 0 && (min_rem_ms < 0 || delay244 < min_rem_ms)) {
                min_rem_ms = delay244;
            }
        }
''' + a)


def header(s):
    s = once(s, '#pragma once', '#pragma once\n#include "ps5lm-idle244.h"')
    a = '    bool save_manifest(std::unordered_set<uint64_t> * persisted_ids = nullptr);'
    s = once(s, a, a + '''
    bool from_manifest244 = false;
    int64_t publish_idle244();''')
    a = '    bool                            manifest_enabled_ = false;'
    return once(s, a, a + '''
    uint64_t first_new_state244 = 0;
    std::vector<uint64_t> manifest_key244() const;
    std::vector<uint64_t> manifest_attempt244;
    bool manifest_recovered244 = false;
    bool manifest_pending244 = false;
    int64_t manifest_retry_us244 = 0;
    idle244::Backoff manifest_backoff244;''')


def scheduler(s):
    # Only validated entries from startup precede this ID. A later restore
    # from a state saved in the same process is a different measurement.
    a = 'states = std::move(loaded_states);'
    s = once(s, a, a + '\n        first_new_state244 = next_state_id_;')
    a = 'snapshot244 = it_best != states.end();'
    s = once(s, a, a + '''
        from_manifest244 = snapshot244 && it_best->on_disk() &&
            it_best->id != 0 && it_best->id < first_new_state244;''')
    # A primary read seeds the key before quota eviction. A .previous recovery
    # must republish its surviving entries, even if no new state is allocated.
    s = once(s, 'if(read244(original244))return true;', '''if(read244(original244)){
        manifest_attempt244=manifest_key244();
        return true;
    }''')
    # Only the shutdown path hands off file ownership. Pinning checkpoints on
    # every idle save would leak evicted tickets and their byte quota.
    s = once(s, 'for(auto &t:retain244)t->retain244=true;',
             'if(persisted_ids) for(auto &t:retain244)t->retain244=true;')
    a = 'bool server_prompt_cache::save_manifest(std::unordered_set<uint64_t> * persisted_ids) {'
    s = once(s, a, IDLE + a)
    # A temporary serialization failure must not replace the last valid idle
    # manifest with an empty list. Preserve best-effort shutdown semantics.
    a = '''            ss.tokens = st->prompt.tokens.serialize();
        } catch (const std::exception &) {
            continue;
        }
        if (ss.tokens.empty() || (ss.tokens.size() % sizeof(llama_token)) != 0) {
            continue;
        }'''
    s = once(s, a, a.replace('            continue;', '''            if (!persisted_ids) return false;
            continue;'''))
    # An empty cache is a clear. Failure to serialize live states is not.
    # Only a successful clear or writer.finish() ends fallback protection.
    for empty, action in (
        ('disk_states', '''{
        if (!clear_manifest244(manifest_path)) return false;
        manifest_recovered244 = false;
        return true;
    }'''),
        ('ser_states', 'return false;'),
    ):
        s = once(s, '''    if (''' + empty + '''.empty()) {
        std::error_code rm_ec;
        std::filesystem::remove(manifest_path, rm_ec);
        if(index244())std::filesystem::remove(manifest_path+".previous",rm_ec);
        return true;
    }''', '    if (' + empty + '.empty()) ' + action)
    # Shutdown can fail before the first idle commit. Use the existing
    # handoff for surviving restored states only, including incremental files.
    s = once(s, 'if (persisted && !persisted_ids.empty()) {',
             'if ((persisted && !persisted_ids.empty()) || manifest_recovered244) {')
    a = 'if (!state.on_disk() || persisted_ids.count(state.id) == 0) {'
    s = once(s, a, '''if (!state.on_disk()) continue;
            const bool recovered244 = manifest_recovered244 && state.id < first_new_state244;
            if (recovered244) {
                for (const auto &cp : state.prompt.checkpoints)
                    if (cp && cp->ssd11) cp->ssd11->retain244 = true;
            } else if (persisted_ids.count(state.id) == 0) {''')
    # This anchor follows the existing duplicate/promotion path and precedes
    # opening any of the target, draft or speculative-state files.
    a = '    size_t   size_tgt = 0;\n    uint64_t hash_tgt = 0;'
    for ctx in ('ctx_tgt', 'ctx_dft'):
        call = f'llama_state_seq_save_stream({ctx}, id_slot, &dummy_tok, 0,'
        if s.count(call) != 1 or s.index(call) < s.index(a):
            raise ValueError('expected a token-free sequence stream for ' + ctx)
    return once(s, a, PREFLIGHT + a)


IDLE = r'''static bool clear_manifest244(const std::string &path) {
    std::error_code ec;
    std::filesystem::remove(path + ".previous", ec);
    if (ec) return false;
    std::filesystem::remove(path, ec);
    return !ec;
}

// Server thread only. Disk states get fresh IDs on creation. Include order
// (eviction priority) and the allocator cursor, without keeping KV references.
std::vector<uint64_t> server_prompt_cache::manifest_key244() const {
    std::vector<uint64_t> key;
    for (const auto &st : states) {
        if (st.on_disk()) key.push_back(st.id);
    }
    if (!key.empty()) key.push_back(next_disk_id);
    return key;
}

int64_t server_prompt_cache::publish_idle244() {
    if (!manifest_enabled_ || disk_disabled || disk_dir.empty()) return -1;
    // A spill can finish after the first reap, including during slot presave.
    // Its paths are authoritative only after the server has consumed its job.
    reap_shadow_spill_nonblocking();
    if (spill_job_) return 100;

    auto key = manifest_key244();
    if (key != manifest_attempt244) {
        manifest_attempt244 = std::move(key);
        manifest_pending244 = true;
        manifest_backoff244 = {};
        manifest_retry_us244 = 0;
    }
    if (!manifest_pending244 || !manifest_backoff244.eligible(0)) return -1;
    const int64_t left = manifest_retry_us244 - ggml_time_us();
    if (left > 0) return (left + 999) / 1000;
    if (writer11.busy()) return 100;

    manifest_backoff244.begin();
    const int64_t start = ggml_time_us();
    bool ok = false;
    try {
        ok = save_manifest();
    } catch (const std::exception &) {
        // Report the failed publication without logging file names or text.
        ok = false;
    }
    const int64_t end = ggml_time_us();
    const int64_t retry = ok ? 0 : manifest_backoff244.failure(0);
    manifest_pending244 = !ok;
    manifest_retry_us244 = end + retry * 1000;
    ps5lm13::log("idle_manifest ok=%d disk=%zu us=%lld retry_ms=%lld",
        int(ok), manifest_attempt244.empty() ? size_t(0) : manifest_attempt244.size()-1,
        (long long)(end-start), (long long)retry);
    return retry > 0 ? retry : -1;
}

'''


PREFLIGHT = r'''    // F21. The stream has three u32 fields and no tokens. The size API
    // includes the in-memory magic and sequence ID instead (two u32 fields).
    const size_t cap244 = anchor && limit_anchor_bytes ? limit_anchor_bytes : limit_bytes;
    if (cap244) {
        static_assert(sizeof(llama_seq_id) == sizeof(uint32_t), "check sequence framing");
        const size_t main244 = llama_state_seq_get_size(ctx_tgt, id_slot);
        const size_t draft244 = ctx_dft ? llama_state_seq_get_size(ctx_dft, id_slot) : 0;
        const size_t spec244 = spec ? spec->size() : 0;
        const size_t extra244 = sizeof(uint32_t) * (ctx_dft ? 2 : 1);
        if (!main244 || (ctx_dft && !draft244)) {
            ps5lm13::log("sys_preflight244 task=%d skip=unknown anchor=%d",
                ps5lm13::stats().task.load(), int(anchor));
            return fail(false);
        }
        if (cap244 < extra244 || !ps5lm_ssd::fits15(main244, draft244, spec244, cap244-extra244)) {
            ps5lm13::log("sys_preflight244 task=%d skip=limit anchor=%d main=%zu draft=%zu spec=%zu extra=%zu cap=%zu",
                ps5lm13::stats().task.load(), int(anchor), main244, draft244, spec244, extra244, cap244);
            return fail(true);
        }
    }

'''
