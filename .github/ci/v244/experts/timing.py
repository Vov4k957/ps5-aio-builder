"""Trace critical-path expert readiness without forcing Vulkan synchronization."""
from .overlay import once


def after(s, anchor, code):
    return once(s, anchor, anchor + '\n' + code)


def moe(s):
    anchor = 'const bool on_disk = !l.srcs.empty();'
    s = after(s, anchor, '''        if(b2310::work.obs.on && b2310::active()){
            auto &tail=b2310::work.obs.tail;
            tail.p={};
            if(on_disk && devices[g.id].direct_vram && cpu.empty() && g.lru.n_expert==256 &&
               unsigned(il)<40 && n_used==8 && l.experts.size()==3 &&
               g.lru.uniq.size()==n_hit+fills.size()){
                const auto width=l.experts[0]->nb[2]+l.experts[1]->nb[2]+l.experts[2]->nb[2];
                tail.start(block236::active,il,ps5lm22::index(),kind==1,backend,
                           g.lru.uniq.size(),n_hit,width);
            }
        }''')
    for call in ('model.read_ranges_begin(reqs.data(), reqs.size());',
                 'model.read_ranges(reqs.data(), reqs.size(), next_pf_reqs, next_pf_n);'):
        s = once(s, call, '''if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.demand(il);
                    '''+call)
    s = after(s, 'if(kind!=2 && ovl.active){',
              '            if(b2310::work.obs.on)b2310::work.obs.tail.p={};')
    s = after(s, 'if (kind == 2) {\n            prof_guard.count_layer = false;',
              '            if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.sample();')
    return after(s, 'inflight236.clear();\n        if(!current)return;',
                 '        if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.finish(il,tag,current);')


def model(s):
    # The last useful byte is in its final expert bank when the copier returns,
    # including a prefetch hit or a synchronous fallback. Do not time a later
    # prediction, slot-map publication or another layer's copy as data readiness.
    for call, count in (
        ('copier.run(copy_jobs_tmp, total_bytes);', 'total_bytes'),
        ('copier.run(copy_jobs_tmp, pf_copy_bytes);', 'pf_copy_bytes'),
        ('files[r.file]->read_at(r.offs, r.dst, r.size);', 'r.size'),
        ('files[it.file]->read_at(it.offs, it.dst, it.size);', 'it.size'),
    ):
        s = after(s, call, '            if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.copied('+count+');')
    anchor = '        }\n        if (apr_items_tmp.empty()) {'
    s = once(s, anchor, '''            if(b2310::work.obs.on && b2310::active()){
                size_t bytes244=0;
                for(const auto &fr:fallback_reqs_tmp)bytes244+=fr.size;
                b2310::work.obs.tail.copied(bytes244);
            }
'''+anchor)
    for call in ('total_wait_us += w_us;', 'pf_wait_us += elapsed13;'):
        s = after(s, call, '            if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.sample();')
    # Bound a transition during the final copy as tightly as the available fence allows.
    for call in ('copier.run(copy_jobs_tmp, total_bytes);', 'copier.run(copy_jobs_tmp, pf_copy_bytes);'):
        s = once(s, call, 'if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.sample();\n            '+call)
    # Take the clock immediately around each host call, without changing
    # bank lifetime or waiting for the GPU. Let the original rc escape.
    for kind, call in (
        ('apr_wait', 'rc = sceKernelAprWaitCommandBuffer(w_ids[cur_bank]);'),
        ('pf_wait', 'const int rc = sceKernelAprWaitCommandBuffer(pf_banks[b].cmd_id);'),
        ('copier', 'copier.run(copy_jobs_tmp, total_bytes);'),
        ('copier', 'copier.run(copy_jobs_tmp, pf_copy_bytes);'),
        ('fallback', 'files[r.file]->read_at(r.offs, r.dst, r.size);'),
        ('fallback', 'files[it.file]->read_at(it.offs, it.dst, it.size);'),
    ):
        stamp = kind + '_start244'
        s = once(s, call, f'''const auto {stamp}=b2310::work.obs.on && b2310::active() ? ps5lm13::us() : 0;
            {call}
            if({stamp})b2310::work.obs.span(b2310::Obs244::{kind},{stamp},ps5lm13::us());''')
    return s


def vulkan(s):
    # Use the graph's actual submission (including successfully prerecording
    # one), not an earlier recording pass. The stock per-node timer serializes
    # work and would destroy this overlap. No new waits, queries or command buffers.
    entry = 'static enum ggml_status ggml_backend_vk_graph_compute(ggml_backend_t backend, ggml_cgraph * cgraph) {'
    ctx = 'ggml_backend_vk_context * ctx = (ggml_backend_vk_context *)backend->context;'
    at = s.index(ctx, s.index(entry))+len(ctx)
    s = s[:at]+'''
    if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.graph(backend,ctx);'''+s[at:]
    anchor = '''        if (ctx->device->serialize_submissions) {
            ggml_vk_submit(subctx, ctx->fence);'''
    s = once(s, anchor, '''        if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.submit(ctx,nullptr);
'''+anchor)
    anchor = '''} else if (subctx->exit_tensor_idx >= 0 && !ctx->device->async_use_transfer_queue) {
            ggml_vk_submit(subctx, ctx->fence);'''
    s = once(s, anchor, '''} else if (subctx->exit_tensor_idx >= 0 && !ctx->device->async_use_transfer_queue) {
            if(b2310::work.obs.on && b2310::active()){
                b2310::work.obs.tail.submit(ctx,+[](void *raw)->int{
                    auto *c=static_cast<ggml_backend_vk_context *>(raw);
                    if(!c->fence_pending)return -1;
                    try{
                        const auto result=c->device->device.getFenceStatus(c->fence);
                        return result==vk::Result::eSuccess?1:result==vk::Result::eNotReady?0:-1;
                    }catch(const vk::SystemError &){return -1;}
                });
            }
            ggml_vk_submit(subctx, ctx->fence);''')
    wait = s.index('void ggml_vk_wait_for_fence(ggml_backend_vk_context * ctx) {')
    end = s.index('\n}',wait)
    anchor = 'ctx->device->device.resetFences({ ctx->fence });'
    body = once(s[wait:end],anchor,'''if(b2310::work.obs.on && b2310::active())b2310::work.obs.tail.signalled(ctx);
    '''+anchor)
    return s[:wait]+body+s[end:]
