"""History reuse in the final, profile-aware server sources."""
from edit import once


def server(s):
    # The existing equivalence proof maps all message spans too. Use precisely
    # that path before an expensive park, but only for a complete continuation.
    a = s.index('        // PS5LM: where the slot\'s tokens stop matching')
    b = s.index('        slot.view17.owner=task.role17;', a)
    reply = s[a:b]
    s = s[:a] + '        align_reply244(slot,task,false);\n\n' + s[b:]
    reply = once(reply, 'n_cached + next.size() - n_next < (size_t) slot.n_ctx',
                 '(!full_only || (n_cached==cached.size() && n_next<next.size())) &&\n'
                 '                    n_cached + next.size() - n_next < (size_t) slot.n_ctx')
    a = '    bool launch_slot_with_task(server_slot & slot, server_task && task) {'
    s = once(s, a, '''    void align_reply244(server_slot & slot, server_task & task, bool full_only) {
''' + reply + '    }\n\n' + ROUTE + a)
    s = once(s, 'prompt_cache && (plan.update_cache || (solo17 && from_aux17))',
             'prompt_cache && ((solo17 && from_aux17) || search_history244(*slot,task,plan.update_cache))')
    # One request owns these offsets. They are hints for future captures,
    # never permissions to skip tokens or to load another request's state.
    s = once(s, 'int64_t boundary244 = 0;', '''int64_t boundary244 = 0;
    int64_t common244 = 0, ready244 = 0, split244 = 0, edge244 = 0;
    bool diverged244 = false, planned244 = false;''')
    s = once(s, 'slot.boundary244=0;', '''slot.boundary244=0;
        slot.common244=slot.ready244=slot.split244=slot.edge244=0;
        slot.diverged244=slot.planned244=false;''')
    a = 'n_past = slot.prompt.tokens.get_common_prefix(input_tokens);'
    s = once(s, a, a + '''
                        slot.common244=n_past;
                        slot.diverged244=n_past<int64_t(slot.prompt.tokens.size());
                        if(slot.lookup244==slot.task->id && prompt_cache && prompt_cache->selected20>=n_past){
                            slot.common244=prompt_cache->selected20;
                            slot.diverged244=true;
                        }''')
    a = 'slot.stats.n_prompt_cached    = n_past;'
    s = once(s, a, '''slot.ready244=n_past;
                    ''' + a)
    # view233 is immutable, user-bound and expiring. Its old 128K cutoff
    # made estimates unavailable for valid 148K through 256K profiles.
    s = once(s, 'n233>0 && n233<=131072 && size_t(n233)<=prompt.tokens.size()',
             'n233>0 && n233<=n_ctx && n233<=262144 && size_t(n233)<=prompt.tokens.size()')
    a = 'const auto reused244=slot.stats.n_prompt_cached;'
    s = once(s, a, a + '''
                if (prompt_cache && prompt_cache->history_cap244 && slot.task->role17==ps5lm17::Role::chat)
                    ps5lm13::log("history244 task=%d common=%lld ready=%lld used=%lld replay=%lld fork=%lld edge=%lld",
                        slot.task->id,(long long)slot.common244,(long long)slot.ready244,(long long)reused244,
                        (long long)std::max<int64_t>(0,slot.common244-reused244),
                        (long long)slot.split244,(long long)slot.edge244);''')
    return captures(s)


ROUTE = '''    bool search_history244(server_slot &slot, server_task &task, bool requested) {
        if(!prompt_cache->history_cap244 || prompt_cache->disk_disabled ||
           task.type!=SERVER_TASK_TYPE_COMPLETION || task.role17!=ps5lm17::Role::chat ||
           !task.params.cache_prompt || task.is_stateless() || task.isolated2311() ||
           task.is_parent() || task.is_child() || task.n_tokens_shared ||
           !task.params.lora.empty() || task.params.introspect.want_interventions() ||
           task.tokens.empty() || task.tokens.has_mtmd || slot.prompt.tokens.has_mtmd)return requested;

        const auto &live=slot.prompt.tokens;
        if(live.empty())return requested || !prompt_cache->states.empty();
        if(!ltrial::trial.same(params_base.lora_adapters,slot.prompt.lora))return requested;
        const int64_t old=live.size();
        const int64_t step=std::max<int64_t>(1,params_base.checkpoint_min_step);
        int64_t common=live.get_common_prefix(task.tokens);
        if(!requested && old-common<step && prompt_cache->states.empty())return false;
        if(common>0 && common<old && common<int64_t(task.tokens.size()) &&
           slot.alora_invocation_start<0 && !lora_all_alora(slot.prompt.lora)){
            align_reply244(slot,task,true);
            common=live.get_common_prefix(task.tokens);
        }
        // A match is only a way to enter the normal costed lookup. On a
        // short edit a parked pair can beat even a slightly longer live
        // match when the live branch would rewind much further.
        auto better_branch=[&](int64_t past){
            for(const auto &st:prompt_cache->states){
                if(st.prompt.tokens.size()<=size_t(past) || st.prompt.tokens.has_mtmd ||
                   !ltrial::trial.same(slot.prompt.lora,st.prompt.lora) ||
                   !st.disk_is_seq_file || !st.disk_size_tgt || !st.disk_size_dft)continue;
                const auto lcp=st.prompt.tokens.get_common_prefix(task.tokens);
                if(lcp>past && ps5lm19::plan(st.prompt,lcp,task.tokens.size(),
                                             st.prompt.n_tokens()-1).n_past>past)return true;
            }
            return false;
        };
        // Do not park a direct continuation merely because the new input
        // dwarfs the old one. A longer saved continuation may still win.
        if(common==old && old<int64_t(task.tokens.size())){
            const auto mt=llama_get_memory(ctx_tgt),md=llama_get_memory(ctx_dft);
            if(mt && md && ps5lm19::positioned(old,llama_memory_seq_pos_min(mt,slot.id),
                       llama_memory_seq_pos_max(mt,slot.id)) &&
               ps5lm18::pair_shape(old,old-1,llama_memory_seq_pos_min(md,slot.id),
                       llama_memory_seq_pos_max(md,slot.id),llama_model_n_swa(model_dft)))
                return better_branch(old);
            return true;
        }
        if(requested)return true;
        // The normal scheduler ignores edits with >=50% common history.
        // Protect a substantial outgoing branch. For short differences only
        // enter the costed lookup if an alternative can actually do better.
        if(old-common>=step)return true;
        if(prompt_cache->states.empty())return false;
        const auto mt=llama_get_memory(ctx_tgt);
        const auto eval=common-int(common==int64_t(task.tokens.size()));
        const auto lo=mt && eval>0 && draft_covers12(slot.id,eval,false)
            ? llama_memory_seq_pos_min(mt,slot.id) : -1;
        const auto past=lo<0 ? 0 : ps5lm19::plan(slot.prompt,common,task.tokens.size(),lo).n_past;
        return better_branch(past);
    }

'''


def captures(s):
    # Plan once, at the beginning of replay. A hint only splits the input
    # loop. The normal pin path still checks target, draft, SWA and position.
    a = 'const auto user13=slot.task->params.message_spans.first_user_message_pos();'
    s = once(s, a, a + PLAN)
    s = once(s, 'if (plan11.at(here)) {', 'if (history_pin244(here)) {')
    s = once(s, 'plan11.at((int64_t)slot.prompt.n_tokens())',
             'history_pin244((int64_t)slot.prompt.n_tokens())')
    a = 'const char * role = here == tail9 ? "pre-generation" :'
    s = once(s, a, '''const char * role = here == slot.split244 ? "fork" :
                                here == slot.edge244 ? "message" : here == tail9 ? "pre-generation" :''')
    a = 'if (disk11 && cur.ssd11 && slot.task && cur.n_tokens==slot.resume11 &&'
    s = once(s, a, '''if (disk11 && cur.ssd11 && (cur.n_tokens==slot.split244 || cur.n_tokens==slot.edge244)){
            cur.ssd11->fork244=policy232::now();
            cur.ssd11->history_optional244=optional15 && !pinned && !sys_boundary;
        }
        ''' + a)
    # Optional work cannot flush an unrelated parked conversation to make
    # room. queue_checkpoint11 already has a no-eviction path with headroom.
    s = once(s, 'if (disk11 && !prompt_cache->queue_checkpoint11(cur,ps5lm17::auxiliary(slot.view17.owner))) {',
             '''if (disk11 && !prompt_cache->queue_checkpoint11(cur,ps5lm17::auxiliary(slot.view17.owner) ||
                (prompt_cache->history_cap244 && optional15 && !pinned && !sys_boundary))) {''')
    a = 'perf15.finish(task->id,task->queued13,aborted13);'
    return once(s, a, a + '''
                    if(planned244 && !aborted13 && !perf15.cancelled && !ps5lm13::restart_needed() &&
                       stats.n_gen>0 && ctx_tgt && ctx_dft){
                        const auto mem244=llama_get_memory(ctx_tgt);
                        const auto end244=mem244?int64_t(llama_memory_seq_pos_max(mem244,id))+1:0;
                        ps5lm_ssd::mark_history244(prompt.checkpoints,
                            std::min<int64_t>(end244,prompt.tokens.size()),false);
                    }''')


PLAN = '''
                    if(pin9 && !slot.planned244 && prompt_cache && prompt_cache->history_cap244 &&
                       stride10>0 && tail9>origin10 && slot.task->role17==ps5lm17::Role::chat &&
                       slot.task->params.cache_prompt && !slot.task->is_stateless() && slot.can_split() &&
                       !slot.task->isolated2311() && prefix_profile244(slot)){
                        slot.planned244=true;
                        const int64_t gap=std::max<int64_t>(1,params_base.checkpoint_min_step);
                        const int64_t half=std::max<int64_t>(1,gap/2);
                        const auto align244=[&](int64_t n)->int64_t{
                            if(n<=origin10 || n>=total9)return 0;
                            n-=(n-origin10)%stride10;
                            if(n<=cached9 || n<=first9 || n>=tail9 || n-cached9<half)return 0;
                            return n;
                        };
                        const auto fork=std::min<int64_t>(slot.common244,total9-1);
                        if(slot.diverged244 && fork>user13 && fork>0){
                            ps5lm_ssd::mark_history244(slot.prompt.checkpoints,fork,true);
                            slot.split244=align244(fork);
                        }
                        // Large tool results and pasted source both have exact
                        // post-template offsets. Never parse their text as roles.
                        if(!slot.split244 && user13>=0){
                            for(const auto &span:slot.task->params.message_spans.spans){
                                if(int64_t(span.pos)>user13 && int64_t(span.len)>=gap){
                                    auto n=align244(int64_t(span.pos));
                                    if(n>slot.edge244)slot.edge244=n;
                                }
                            }
                        }
                    }
                    const auto history_pin244=[&](int64_t n){
                        return plan11.at(n) || (n>0 && (n==slot.split244 || n==slot.edge244));
                    };'''


def ssd(s):
    a = 'bool turn20=false;'
    s = once(s, a, a + '''
    uint64_t fork244=0, completed244=0; // server thread only, hints never authorize reuse
    bool history_optional244=false;''')
    a = 'template<class P> void trim(P &points,'
    s = once(s, a, MARK + a)
    a = 'int64_t stable244=-1;'
    s = once(s, a, a + '''
        // Soft budget: at most one fork and one completed turn per list.
        // Leave the remaining slots to system, resume, tail and grid points.
        int64_t fork244=-1,completed244=-1;
        uint64_t fork_time=0,completed_time=0;
        if(limit>=4)for(const auto &p:points){
            if(!usable_history244(p))continue;
            const auto &t=*p->ssd11;
            if(t.fork244>fork_time){fork_time=t.fork244;fork244=p->n_tokens;}
            if(limit>=8 && t.completed244>completed_time){
                completed_time=t.completed244;completed244=p->n_tokens;
            }
        }''')
    a = 'if ((*i)->n_tokens==stable244 ||'
    s = once(s, a, '''if((*i)->n_tokens==fork244 || (*i)->n_tokens==completed244 ||
               ((*i)->ssd11 && (*i)->ssd11->state.load()==0))continue;
            ''' + a)
    a = 'return !p->pinned && p!=points.back() && p->n_tokens!=resume &&'
    s = once(s, a, '''return p->n_tokens!=fork244 && p->n_tokens!=completed244 &&
                       (!p->ssd11 || p->ssd11->state.load()!=0) &&
                       !p->pinned && p!=points.back() && p->n_tokens!=resume &&''')
    # When all normal victims are protected, discard the optional newcomer
    # before falling back to the existing mandatory-pin policy.
    a = '// With a small cap, prefer the latest resume and prompt tail.'
    return once(s, a, '''const auto &t=points.back()->ssd11;
            if(t && t->history_optional244 && !points.back()->pinned && t->state.load()==1){
                points.pop_back();
                continue;
            }
            ''' + a)


MARK = '''template<class P> bool usable_history244(const P &p){
    if(!p || !p->ssd11 || p->n_tokens<=0 || p->pos_min!=p->pos_max ||
       int64_t(p->pos_max)+1!=p->n_tokens)return false;
    const auto &t=*p->ssd11;
    return t.state.load()==1 && !t.cancelled() && t.hash && t.n13==p->n_tokens &&
           t.sizes[0] && t.sizes[1];
}
template<class P> void mark_history244(const P &points,int64_t limit,bool fork){
    for(auto i=points.rbegin();i!=points.rend();++i){
        if(!usable_history244(*i) || (*i)->n_tokens>limit)continue;
        auto &t=*(*i)->ssd11;
        (fork?t.fork244:t.completed244)=policy232::now();
        break;
    }
}
'''


def scheduler(s):
    # The outgoing save is allowed to evict older states. Put the best
    # incoming disk candidate last, where the full-pair quota check protects
    # it. The real load reranks after parking and verifies both streams.
    a = 'if(preview232)return paired19 && it_best==states.end() && live22>0 &&'
    s = once(s, a, '''if(preview232 && paired19 && history_cap244 && it_best!=states.end() &&
           it_best->on_disk() && !it_best->spill_in_flight)
            states.splice(states.end(),states,it_best);
        ''' + a)
    # A branch lookup used to consume its only parked snapshot, also when
    # rolling back to a *shorter* prefix. The clone contains token IDs,
    # adapter references and shared tickets, never a second KV payload.
    a = '''        prompt = std::move(it_best->prompt);
        ps5lm_ssd::prune_failed(prompt.checkpoints);'''
    s = once(s, a, '''        bool retain_branch244=history_cap244 && paired19 && !ram19 &&
            it_best->on_disk() && !it_best->spill_in_flight && !it_best->disk_ckpt_size &&
            !it_best->prompt.tokens.has_mtmd && ltrial::trial.valid_list(it_best->prompt.lora);
        if(retain_branch244){
            try { prompt=it_best->prompt.clone(); }
            catch(const std::bad_alloc &){retain_branch244=false;}
        }
        if(!retain_branch244)prompt=std::move(it_best->prompt);
        ps5lm_ssd::prune_failed(prompt.checkpoints);''')
    a = '''        if (it_best->on_disk()) defer_remove_disk_file(*it_best);
        states.erase(it_best);
        if (ram_hit_freed_arena) {'''
    s = once(s, a, '''        if(retain_branch244){
            states.splice(states.end(),states,it_best);
            ps5lm13::log("branch244 task=%d saved=%d common=%d restored=%d manifest=%d restore_us=%llu",
                trace_id,it_best->prompt.n_tokens(),lcp_best,restored19,int(from_manifest244),
                (unsigned long long)(policy232::now()-restoreStart232));
        }else{
            if (it_best->on_disk()) defer_remove_disk_file(*it_best);
            states.erase(it_best);
        }
        if (ram_hit_freed_arena) {''')
    # A failed last publication must not unlink files backing the last idle
    # manifest. The ordinary startup sweep reclaims unreferenced files.
    a = '        persisted = save_manifest(&persisted_ids);'
    return once(s, a, '''        try { persisted = save_manifest(&persisted_ids); }
        catch (...) { persisted=false; }
        if(!persisted && history_cap244){
            writer11.finish();
            for(auto &st:states){
                if(!st.disk_is_seq_file || !st.on_disk())continue;
                for(auto &p:st.prompt.checkpoints)
                    if(ps5lm_ssd::usable_history244(p))p->ssd11->retain244=true;
                st.disk_path.clear();
                st.disk_path_dft.clear();
                st.disk_ckpt_path.clear();
            }
            ps5lm13::log("history244 shutdown=keep_previous");
        }''')
