"""Stream only freshly captured V11 target data. Restores keep their raw format."""
from pathlib import Path
from edit import once


def api(s):
    anchor = '    LLAMA_API size_t llama_state_seq_get_data_ext('
    return once(s, anchor, '''    // Raw partial checkpoint (same bytes as get_data_ext). All callbacks are
    // synchronous. No slot-file / token-count framing, no device snapshot.
    LLAMA_API size_t llama_state_seq_stream_partial244(
            struct llama_context * ctx, llama_seq_id seq_id,
            llama_state_write_cb write_cb, llama_state_acquire_write_buf_cb acquire_cb,
            llama_state_commit_write_buf_cb commit_cb, void * user_data);

''' + anchor)


def context_h(s):
    anchor = '    size_t state_seq_get_data(llama_seq_id seq_id,'
    return once(s, anchor, '''    size_t state_seq_write_raw244(llama_io_write_i & io, llama_seq_id seq_id, llama_state_seq_flags flags);
''' + anchor)


def context(s):
    # Both the reference host serializer and the streaming one call this exact
    # header + state body. The separate size probe remains an independent check.
    old = '''        io->write(&io_magic, sizeof(io_magic));
        io->write(&seq_id, sizeof(seq_id));

        return state_seq_write_data(*io, seq_id, flags);'''
    s = once(s, old, '        return state_seq_write_raw244(*io, seq_id, flags);')
    anchor = 'size_t llama_context::state_seq_get_data(llama_seq_id seq_id,'
    return once(s, anchor, '''size_t llama_context::state_seq_write_raw244(llama_io_write_i & io, llama_seq_id seq_id, llama_state_seq_flags flags) {
    io.write(&io_magic, sizeof(io_magic));
    io.write(&seq_id, sizeof(seq_id));
    return state_seq_write_data(io, seq_id, flags);
}

// Use the bounded single-tensor path even for arbitrarily fragmented input.
// The generic batching implementation allocates four descriptor vectors.
struct partial_writer244 final : llama_io_write_stream {
    using llama_io_write_stream::llama_io_write_stream;
    void write_tensor_n(const ggml_tensor *const *ts,const size_t *offsets,const size_t *sizes,size_t n) override {
        llama_io_write_i::write_tensor_n(ts,offsets,sizes,n);
    }
};

size_t llama_state_seq_stream_partial244(llama_context *ctx, llama_seq_id seq_id,
        llama_state_write_cb write_cb, llama_state_acquire_write_buf_cb acquire_cb,
        llama_state_commit_write_buf_cb commit_cb, void *user_data) {
    if (!ctx || !write_cb || !acquire_cb || !commit_cb) return 0;
    try {
        ctx->synchronize();
        partial_writer244 io(write_cb, user_data, acquire_cb, commit_cb);
        return ctx->state_seq_write_raw244(io, seq_id, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
    } catch (...) {
        return 0;
    }
}

''' + anchor)


def pair(s):
    s = once(s, 'template<class C> bool valid(const C & c) {',
             'template<class C> bool valid_size244(const C & c,size_t target) {')
    old = '!c.data_tgt.empty() && !c.data_dft.empty() && c.data_dft.size() <= max_draft_bytes;\n}'
    return once(s, old, '''target!=0 && !c.data_dft.empty() && c.data_dft.size() <= max_draft_bytes;
}
template<class C> bool valid(const C & c) {
    return valid_size244(c,c.data_tgt.size());
}''')


def queue(s):
    anchor = '    bool has_pending_urgent_task();'
    return once(s, anchor, anchor + '''

    // The slot thread can be filling a checkpoint while cancel is posted.
    // Observe the specific cancellation without consuming/reordering tasks.
    bool checkpoint_stop244(int target) {
        std::lock_guard<std::mutex> lock(mutex_tasks);
        const auto cancelled=[&](const auto &tasks) {
            for (const auto &t : tasks)
                if (t.type==SERVER_TASK_TYPE_CANCEL && t.id_target==target) return true;
            return false;
        };
        return !running || cancelled(queue_tasks) || cancelled(queue_tasks_unhandled);
    }''')


def server(s):
    s = once(s, '''        try {
            cur.update_tgt(ctx_tgt, slot.id, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);''',
             '''        size_t target_bytes244=0;
        try {
            if (disk11) {
                if (!ctx_tgt) return;
                target_bytes244=llama_state_seq_get_size_ext(ctx_tgt,slot.id,LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
                if (!target_bytes244) return;
                llama_synchronize(ctx_tgt); // preserve the target fence before draft capture
            } else {
                cur.update_tgt(ctx_tgt, slot.id, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
                target_bytes244=cur.data_tgt.size();
            }''')
    s = once(s, 'if (paired12() && !ps5lm_pair::valid(cur)) return;',
             'if (paired12() && !ps5lm_pair::valid_size244(cur,target_bytes244)) return;')
    s = once(s, 'cur.data_tgt.size(),cur.data_dft.size(),cur.data_spec.size()',
             'target_bytes244,cur.data_dft.size(),cur.data_spec.size()')
    s = once(s, '        const auto bytes11=cur.size();',
             '''        if (!ps5lm_ssd::fits15(target_bytes244,cur.data_dft.size(),cur.data_spec.size(),SIZE_MAX)) return;
        const auto bytes11=target_bytes244+cur.data_dft.size()+cur.data_spec.size();''')
    old = '''        if (disk11 && !prompt_cache->queue_checkpoint11(cur,ps5lm17::auxiliary(slot.view17.owner) ||
                (prompt_cache->history_cap244 && optional15 && !pinned && !sys_boundary))) {
            ps5lm13::log("skip task=%d n=%lld reason=queue",id_task,(long long)cur.n_tokens);
            SLT_WRN(slot, "V11 SSD checkpoint skipped n=%lld, check disk space\\n", (long long)cur.n_tokens);
            return;
        }'''
    return once(s, old, '''        if (disk11) {
            const ps5lm_ssd::Target244 target{target_bytes244,
                [&](auto write,auto acquire,auto commit,void *user) {
                    return llama_state_seq_stream_partial244(ctx_tgt,slot.id,write,acquire,commit,user);
                },
                [&]{return queue_tasks.checkpoint_stop244(id_task);}};
            const bool transient=ps5lm17::auxiliary(slot.view17.owner) ||
                (prompt_cache->history_cap244 && optional15 && !pinned && !sys_boundary);
            const auto start=ps5lm13::us();
            if (target.stop() || !prompt_cache->queue_checkpoint11(cur,transient,&target)) {
                ps5lm13::log("skip task=%d n=%lld reason=queue",id_task,(long long)cur.n_tokens);
                SLT_WRN(slot, "V11 SSD checkpoint skipped n=%lld, queue or stream unavailable\\n", (long long)cur.n_tokens);
                return;
            }
            ps5lm13::log("target_stream task=%d n=%lld bytes=%zu producer_us=%llu",id_task,
                (long long)cur.n_tokens,target_bytes244,ps5lm13::us()-start);
        }''')


def scheduler_h(s):
    return once(s, 'queue_checkpoint11(common_prompt_checkpoint & cp, bool transient17=false);',
                'queue_checkpoint11(common_prompt_checkpoint & cp, bool transient17=false, const ps5lm_ssd::Target244 *target=nullptr);')


def scheduler(s):
    old = '''bool server_prompt_cache::queue_checkpoint11(common_prompt_checkpoint & cp, bool transient17) {
    if (!ps5lm_ssd::fits15(cp.data_tgt.size(),cp.data_dft.size(),cp.data_spec.size(),SIZE_MAX)) return false;
    const size_t n = cp.data_tgt.size()+cp.data_dft.size()+cp.data_spec.size();'''
    s = once(s, old, '''bool server_prompt_cache::queue_checkpoint11(common_prompt_checkpoint & cp, bool transient17,
        const ps5lm_ssd::Target244 *target) {
    const size_t bytes=target?target->bytes:cp.data_tgt.size();
    if (!bytes || cp.ssd11 || (target && !cp.data_tgt.empty()) ||
        !ps5lm_ssd::fits15(bytes,cp.data_dft.size(),cp.data_spec.size(),SIZE_MAX)) return false;
    const size_t n = bytes+cp.data_dft.size()+cp.data_spec.size();''')
    return once(s, 'return writer11.post(cp,path);', 'return writer11.post(cp,path,target);')


def ssd(s):
    s = once(s, '#include <cstring>', '''#include <cstring>
#include <condition_variable>
#include <functional>
#include <mutex>
#include <stdexcept>''')
    signature = 'template<class C> bool io(const std::shared_ptr<Ticket>& t,C &c,bool read,const char *& why) {'
    pipe = Path(__file__).with_name('checkpoint-pipe.inc').read_text()
    s = once(s, signature, pipe + '\n' + signature.replace('why)', 'why,Pipe244 *pipe=nullptr)'))
    s = once(s, 'else if (!transfer(f,c.data_tgt,read,h,times,*t)) failure="target_io";',
             '''else if (pipe ? !pipe->drain(f,h,times,*t) : !transfer(f,c.data_tgt,read,h,times,*t)) failure="target_io";''')
    # Keep normal close/abort and .part cleanup even on an exception from
    # a transfer or a failed condition variable while the file is open.
    start = s.index('    if (!opened) failure=!attempt?')
    end = s.index('    const U closing=us();', start)
    transfers = s[start:end]
    s = once(s, transfers, '    try {\n' + ''.join('    '+line for line in transfers.splitlines(True)) +
             '''    } catch (...) {
        if (!pipe) throw;
        failure="stream_exception";
    }
''')
    s = once(s, 'bool post(C &cp,const std::string &path) {',
             'bool post(C &cp,const std::string &path,const Target244 *source=nullptr) {')
    s = once(s, '        if (cp.data_tgt.empty() || cp.ssd11) return false;',
             '''        const size_t bytes=source?source->bytes:cp.data_tgt.size();
        if (!bytes || cp.ssd11 || !fits15(bytes,cp.data_dft.size(),cp.data_spec.size(),SIZE_MAX) ||
            (source && (!cp.data_tgt.empty() || !source->save || !source->stop))) return false;''')
    s = once(s, '            t->sizes[0]=cp.data_tgt.size();',
             '''            auto pipe=source?std::make_shared<Pipe244>():nullptr;
            t->sizes[0]=bytes;''')
    s = once(s, 'const auto used13=capacity13(*buf);',
             'const auto used13=capacity13(*buf)+(pipe?Pipe244::capacity:0);')
    s = once(s, 'auto run=[buf=std::move(buf),t]() mutable {',
             'auto run=[buf=std::move(buf),t,pipe]() mutable {')
    s = once(s, '                try {ok=io(t,*buf,false,why);} catch (...) {}',
             '''                try {ok=io(t,*buf,false,why,pipe.get());} catch (...) {}
                if (pipe) { pipe->consumer_exit(); pipe.reset(); }''')
    s = once(s, '            try { worker=std::thread(run); } catch (...) { run(); }',
             '''            try { worker=std::thread(run); }
            catch (...) {
                if (!pipe) run();
                else {
                    // There is no synchronous fallback for a two-party pipe.
                    ps5lm13::memory().ckpt_write=0;
                    t->state.store(-1);
                    return false;
                }
            }
            if (pipe && !pipe->produce(*source,*t)) return false;''')
    return s
