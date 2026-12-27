"""Bound foreground waits with a published fallback and one writer."""
from lora.overlay import sub

def writer(s):
    # Use the title's existing memory sampler. Never walk the pool during a read.
    return '#include "pool23.hpp"\n'+s+'''
extern "C" bool ps5lm_read_room244(size_t bytes) noexcept {
    const auto v=pool23::read();
    return v.valid && v.complete && !v.error && v.free<=v.total && v.largest<=v.free &&
        bytes && bytes<=96*pool23::MiB && v.largest>=bytes &&
        v.free>=bytes+384*pool23::MiB;
}
'''

def ssd(s):
    a='struct Writer {'
    s=sub(s,a,'''#if defined(__GNUC__) || defined(__clang__)
extern "C" bool ps5lm_read_room244(size_t) noexcept __attribute__((weak));
#endif
'''+a+'''
    // Only an immutable file with a live owning reference can overlap an
    // unrelated writer. Its payload, hash and ownership precede state=1.
    bool ready244(const std::shared_ptr<Ticket> &t) const {
#if defined(__GNUC__) || defined(__clang__)
        if(!ps5lm_read_room244 || !t || t->meter!=meter || t->state.load(std::memory_order_acquire)!=1 ||
           t->cancelled() || !t->owns_file || !t->hash || !t->sizes[0] || !t->sizes[1] ||
           !fits15(t->sizes[0],t->sizes[1],t->sizes[2],96ULL<<20))return false;
        const auto w=active.lock();
        return w && w!=t && w->state.load(std::memory_order_acquire)==0 &&
            fits15(w->sizes[0],w->sizes[1],w->sizes[2],96ULL<<20) &&
            ps5lm_read_room244(t->bytes());
#else
        (void)t;
        return false;
#endif
    }''')
    a='ReadScratch<C> *scratch=nullptr) {'
    s=sub(s,a,'ReadScratch<C> *scratch=nullptr,bool overlap244=false) {')
    return sub(s,'''        finish();
        auto t=index->ssd11;''','''        auto t=index->ssd11;
        if(!overlap244 || t->state.load(std::memory_order_acquire)!=1)finish();''')

def server(s):
    # Preserve the join for explicit saves, the point currently being
    # produced, weak memory evidence and every profile outside the agent.
    i=s.index('ref11 open_point11(')
    j=s.index('void create_checkpoint(',i)
    part=sub(s[i:j],'prompt_cache->writer11.finish();','''auto &writer244=prompt_cache->writer11;
        const auto source244=writer244.active.lock();
        const bool overlap244=perf && task12>=0 && ltrial::trial.persistent_agent &&
            params_base.n_parallel==1 && paired12() && writer244.ready244(cp->ssd11);
        if(!overlap244)writer244.finish();''')
    a='if (perf) perf->joined(start-t_wait);'
    part=sub(part,a,a+'''
        if(perf && source244)
            ps5lm13::log("writer_wait task=%d n=%lld role=read source_task=%d source_n=%lld wait_us=%lld overlap=%d",
                task12,(long long)cp->n_tokens,source244->task13,source244->n13,
                (long long)(start-t_wait),int(overlap244));''')
    part=sub(part,'auto temp=prompt_cache->writer11.read(cp,task12,&scratch);',
        '''const auto read_start244=b2310::work.obs.on && b2310::active() &&
            ps5lm23::request.task==task12 ? ps5lm13::us() : 0;
        auto temp=prompt_cache->writer11.read(cp,task12,&scratch,overlap244);
        if(read_start244)b2310::work.obs.span(b2310::Obs244::checkpoint,read_start244,ps5lm13::us());''')
    s=s[:i]+part+s[j:]
    a='if (!existing && !merged16) {'
    # The points loop just pruned later boundaries. Do not relax
    # eligibility for rewind itself. Only avoid creating optional near copies.
    return sub(s,a,'''const auto covered244=[&]() -> int64_t {
                                    if(existing || merged16 || !agent244 || !paired12() || !disk_points11() ||
                                       !slot.task->params.cache_prompt || slot.task->is_stateless() || !slot.lora.empty() ||
                                       params_base.n_parallel!=1 || slot.task->role17!=ps5lm17::Role::chat ||
                                       slot.resume11<=0 || tail9<slot.resume11 ||
                                       (here!=slot.resume11 && here!=tail9))return 0;
                                    const int64_t gap=params_base.checkpoint_min_step;
                                    if(gap<=0 || tail9-slot.resume11>std::min<int64_t>(128,gap/2))return 0;
                                    // Never elide a system, anchor or user boundary.
                                    for(int64_t n=slot.resume11;n<=tail9;++n)
                                        if(n==sys13 || n==slot.anchor_pos || n==user13 ||
                                           slot.task->params.message_spans.is_user_start((int32_t)n))return 0;
                                    const bool busy=prompt_cache->writer11.busy();
                                    int64_t best=0;
                                    for(const auto &p:points){
                                        if(!p || p->n_tokens<=0 || p->n_tokens>slot.resume11 ||
                                           p->pos_min!=p->pos_max || p->pos_max!=p->n_tokens-1)continue;
                                        const auto &t=p->ssd11;
                                        if(!t || t->state.load(std::memory_order_acquire)!=1 || !t->owns_file ||
                                           t->cancelled() || !t->hash || t->n13!=p->n_tokens ||
                                           !t->sizes[0] || !t->sizes[1])continue;
                                        // If free, prefer one new resume over two snapshots.
                                        // Under backpressure keep the earlier published pair.
                                        if(!busy && (here!=tail9 || p->n_tokens!=slot.resume11))continue;
                                        if(tail9-p->n_tokens<=std::min<int64_t>(gap,1024)*2)
                                            best=std::max<int64_t>(best,p->n_tokens);
                                    }
                                    return best;
                                }();
                                if(covered244){
                                    ps5lm13::log("coalesce244 task=%d role=%s n=%lld paired=%lld replay=%lld",
                                        slot.task->id,role,(long long)here,(long long)covered244,
                                        (long long)(tail9-covered244));
                                }
                                if (!existing && !merged16 && !covered244) {''')
