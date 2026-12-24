"""Turn failed expert and Swift PLE reads into a failed ubatch, not a title exit."""
from edit import once


def mmap(s):
    # Retry only once, at the exact unread offset. Existing EINTR handling and
    # positive short reads still advance normally. An EOF is never a full page.
    a = 'auto pread_full = [&](int rfd, void * dst, size_t n, size_t n_min, size_t offs) {'
    s = once(s,a,a+'\n            bool retried244=false;')
    a = 'const ssize_t ret = pread(rfd, reinterpret_cast<char *>(dst) + bytes_read, n - bytes_read, (off_t) (offs + bytes_read));'
    return once(s,a,a+'''
                if (!retried244 && (ret==0 || (ret<0 && (errno==EIO || errno==EAGAIN)))) {
                    retried244=true;
                    continue;
                }''')


def model_h(s):
    return once(s,'bool has_apr() const;', 'bool has_apr() const;\n    void drain_reads244() const;')


def model(s):
    a = 'bool llama_model::has_apr() const {'
    return once(s,a,'''void llama_model::drain_reads244() const {
#if defined(__PROSPERO__)
    if (pimpl->apr && pimpl->apr->active) {
        auto &engine=*pimpl->apr;
        std::lock_guard<std::mutex> lock(engine.mtx);
        // Scope236 normally drained demand reads before this point. Also
        // discard speculative banks, including those submitted by a callback.
        engine.drain236();
        for (auto &bank:engine.pf_banks) {
            if (bank.pending) sceKernelAprWaitCommandBuffer(bank.cmd_id);
            bank.pending=false;
            bank.valid=false;
            bank.slots.clear();
            bank.owner236.release();
        }
    }
#endif
}

'''+a)


def moe_h(s):
    a = 'class llama_moe_cache {'
    s = once(s,a,'''// Only thrown on the synchronous input / scheduler callback thread.
struct ps5lm_read_failure244 {};
'''+a)
    return once(s,'~llama_moe_cache();','~llama_moe_cache();\n    void discard_reads244();')


def moe(s):
    for message in ('finish async APR read for layer %d: %s','begin async APR read for layer %d: %s',
                    'read the experts of layer %d from the model file (--moe-stream): %s'):
        a = 'GGML_ABORT("failed to '+message+'", il, err.what());'
        if s.count(a) != (2 if message.startswith('read') else 1):
            raise ValueError('review streaming exception sites: '+message)
        s = s.replace(a,'LLAMA_LOG_ERROR("failed to '+message+r'\n", il, err.what()); throw ps5lm_read_failure244{};')
    # Split B may also be completed lazily by the next lookup.
    a = 'if(ovl.has_reqs)model.read_ranges_finish(nullptr,0,nullptr,0,nullptr,nullptr);'
    s = once(s,a,r'''if(ovl.has_reqs){
                try { model.read_ranges_finish(nullptr,0,nullptr,0,nullptr,nullptr); }
                catch(const std::exception &err){
                    LLAMA_LOG_ERROR("unfinished APR read: %s\n",err.what());
                    throw ps5lm_read_failure244{};
                }
            }''')
    a = 'llama_moe_cache::~llama_moe_cache() = default;'
    return once(s,a,a+'''

void llama_moe_cache::discard_reads244() {
    // All backend work and storage transfers have finished. Keep the allocated
    // banks and graph tensor addresses, but make every expert a miss. Reuse
    // the existing vector capacity, including the in-flight reservation table.
    auto &c=*pimpl;
    c.ovl.active=false;
    c.ovl.has_reqs=false;
    c.ovl.fills.clear();
    c.reqs.clear();
    c.pf_reqs.clear();
    c.pf_reqs_2.clear();
    c.uploads.clear();
    c.pf_prev_il=-1;
    c.shadow_prev_il=-1;
    for (auto &entry:c.shadow2_ring) entry.target_il=-1;
    for (auto &d:c.devices) ggml_backend_set_skip_next_prefix(d.backend,false);
    if (c.buf_host) ggml_backend_buffer_clear(c.buf_host.get(),0xff);
    for (auto &g:c.groups) {
        if (!g.n_slots) continue;
        auto &l=g.lru;
        l.init(int(c.layers.size()),l.n_expert,g.n_slots);
        l.n_filled=0;
        l.seen_gen=0;
        l.inflight236.clear();
        l.loans236=0;
        l.epoch236=0;
        l.phase236=-1;
        l.state236.clear();
        l.resident236.clear();
        l.calls236.clear();
        l.pressure236.clear();
        l.delays236.clear();
        l.heat236.clear();
        l.horizon236.clear();
        l.recent244.clear();
        l.pred244.clear();
        l.tick244=0;
        l.init236(int(c.layers.size()),int(g.layers.size()),l.bytes236);
        for (int32_t il:g.layers) {
            auto *map=c.layers[il].slot_map;
            if (!map) continue;
            auto *slots=static_cast<int32_t *>(map->data);
            std::fill_n(slots,map->ne[1],l.empty);
            l.slot_map[il]=slots;
        }
    }
}''')


def ple(s):
    a = 'GGML_ABORT("failed to read the rows of %s from the model file (--moe-stream): %s", ple->name, err.what());'
    return once(s,a,r'''// No miss has been published. Force ensure() to drop existing
                // tags under this model's lock on the next input.
                cache244.tensor=nullptr;
                LLAMA_LOG_ERROR("PLE read failed: %s\n",err.what());
                throw ps5lm_read_failure244{};''')


def context(s):
    # Catch only the read failure, at the existing status/rollback boundary.
    # No worker throws across a thread boundary. The pread pool joins its
    # workers before propagating a failed read to the scheduler thread.
    a = '    // set the input data for the input tensors'
    b = '    const auto status = graph_compute(res->get_gf(), ubatch.n_tokens > 1);'
    i = s.index(a)
    j = s.index(b,i)
    inputs = s[i:j]
    if inputs.count('res->set_inputs(&ubatch);')!=1:
        raise ValueError('review ubatch inputs')
    body = '\n'.join('    '+line if line else '' for line in inputs.splitlines())
    return once(s,inputs+b,'''    ggml_status status;
    try {
'''+body+r'''
        status = graph_compute(res->get_gf(), ubatch.n_tokens > 1);
    } catch (const ps5lm_read_failure244 &) {
        ggml_backend_sched_synchronize(sched.get());
        model.drain_reads244();
        if (moe_cache) moe_cache->discard_reads244();
        copy_experts.reset();
        gf_res_prev_active=nullptr;
        ggml_backend_sched_reset(sched.get());
        LLAMA_LOG_ERROR("stream244 read_failed=1 reset=1\n");
        ret=GGML_STATUS_FAILED;
        return nullptr;
    }''')
