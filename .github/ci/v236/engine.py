"""v23.4–6: generate only the delta over the tested v23.3 tree."""
from pathlib import Path
import difflib,sys
ci=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:])
model='src/llama-model.cpp'
moe='src/llama-moe-cache.cpp'
graph='src/llama-graph.cpp'
ple='src/models/qwen4exp.cpp'
vk='ggml/src/ggml-vulkan/ggml-vulkan.cpp'
ctx='tools/server/server-context.cpp'
hdr='ggml/include/ps5lm-v23.h'
old='ggml/include/ps5lm-v13.h'
updates={n:(root/n).read_text() for n in [model,moe,graph,ple,vk,ctx,hdr,old]}
updates['ggml/include/ps5lm-block236.h']=(ci/'block.hpp').read_text()
def rep(n,a,b,count=1):
    if updates[n].count(a)!=count:raise ValueError((n,a,updates[n].count(a)))
    updates[n]=updates[n].replace(a,b)
def after(n,a,b):rep(n,a,a+b)
def before(n,a,b):rep(n,a,b+a)
def section(n,start,end,new):
    s=updates[n];i=s.index(start);j=s.index(end,i)
    rep(n,s[i:j],new)
for n in [model,moe,graph,ple,vk,ctx]:
    updates[n]='#include "ps5lm-block236.h"\n'+updates[n]
rep(old,'PS5V23.3 run=','PS5V23.6 run=')
after(ctx,'ps5lm23::begin(slot.task->id,slots.size()==1);','block236::begin();')
# A component can use the telemetry header without including the engine.
before(hdr,'inline void end(int id,bool cancelled)', 'inline thread_local void (*closing236)(bool)=nullptr;\n')
before(hdr,'reset();\n    request.task=-1;', 'if(closing236)closing236(ok);\n    ')
after(ctx,'block236::begin();','ps5lm23::closing236=block236::finish;')
# Point 4: exact aligned union, before assigning a bank. Same descriptor for synchronous chunks.
after(model,'struct pf_bank {','\n        block236::Owner owner236;')
after(ctx,'slot.output22.token(result.tok);','if(ps5lm23::owns(block236::active))++block236::accepted;')
after(model,'size_t   slot_idx;', '\n        block236::U generation236;')
rep(model,'pf_matches_tmp.push_back({ i, b, si });','''pf_matches_tmp.push_back({ i, b, si, bk.owner236.generation });
                        if(bk.pending)++block236::stats().promoted;''')
rep(model,'if (bank_ok[m.bank]) {','''if (bank_ok[m.bank] && pf_banks[m.bank].valid &&
                pf_banks[m.bank].owner236.state==block236::Owner::ready &&
                m.generation236==pf_banks[m.bank].owner236.generation) {
                block236::stats().hits+=r.size;''')
before(model,'std::vector<arange>         pf_ranges_tmp;', '''block236::Plan plan236;
    block236::Owner owners236[2];
    uint32_t active236[2]={INVALID_ID,INVALID_ID};
    block236::U tokens236[2]={};
    void drain236(){
        for(int b=0;b<2;++b){
            if(active236[b]!=INVALID_ID){
                sceKernelAprWaitCommandBuffer(active236[b]);active236[b]=INVALID_ID;
            }
            owners236[b].release();sync_used13(b,0);
        }
        pending_async=false;pending_reqs_tmp.clear();
    }
    struct Scope236 {
        ps5_apr_engine *engine;
        bool ok=false;
        ~Scope236(){if(!ok)engine->drain236();}
    };
    ''')
before(model,'copier.shutdown();','drain236();\n        ')
after(model,'void prefetch_ranges(const llama_read_req * reqs, size_t n) {\n        std::lock_guard<std::mutex> lock(mtx);','\n        if(pending_async){++block236::stats().busy;return;}')
rep(model,'const int next = (pf_cur + 1) % pf_banks_n;', '''const auto &cfg236=block236::opt();
        auto &s236=block236::stats();
        if(cfg236.off)return;
        const int next=cfg236.old?(pf_cur+1)%pf_banks_n:block236::choose(pf_banks,pf_cur,pf_banks_n);
        if(next<0){++s236.busy;return;}
        // Don't displace a bank containing the only existing copy of a request.
        plan236.clear();
        if(!cfg236.old){
            const auto t236=ggml_time_us();
            size_t cap236=pf_banks[next].mem_size;
            if(cfg236.adaptive){
                const auto phase=ps5lm22::index();
                size_t capPhase=phase==1?cap236:phase==2?(3u<<20):(2u<<20);
                if(s236.sent>=4*cap236 && s236.hits*4<s236.sent)capPhase/=2;
                if(s236.sent>=8*cap236 && s236.hits*8<s236.sent)return;
                cap236=std::min(cap236,capPhase);
            }
            for(size_t i=0;i<n;++i){
                const auto &r=reqs[i];
                block236::Span range;
                if(r.file>=file_ids.size()||file_ids[r.file]==INVALID_ID||
                   !block236::align(r.file,r.offs,r.size,file_sizes[r.file],PAGE_ALIGN,range))continue;
                bool found=false;
                for(int b=0;b<pf_banks_n&&!found;++b)if(b!=next&&pf_banks[b].valid){
                    for(auto &slot:pf_banks[b].slots)if(slot.file==r.file && slot.a_off<=range.lo &&
                       slot.a_off+slot.a_len>=range.hi){found=true;break;}
                }
                if(found){++s236.duplicate;continue;}
                // Reuse the existing range instead of replacing its bank.
                if(pf_banks[next].valid)for(const auto &slot:pf_banks[next].slots)
                    if(slot.file==r.file && slot.a_off<=range.lo && slot.a_off+slot.a_len>=range.hi){
                        ++s236.duplicate;return;
                    }
                const auto was=plan236.used;
                if(!plan236.add(range,cap236)){
                    ++s236.skipped;ps5lm13::memory().pf_cap_skips.fetch_add(1,std::memory_order_relaxed);
                }else if(plan236.used==was)++s236.duplicate;
            }
            s236.scan_us+=ggml_time_us()-t236;
            if(plan236.parts.empty())return;
        }''')
after(model,'sceKernelAprWaitCommandBuffer(bk.cmd_id);','\n            bk.owner236.release();')
before(model,'pf_ranges_tmp.clear();','''bk.owner236.release();
        size_t used=0;
        if(!cfg236.old){
            for(const auto &r:plan236.parts){
                bk.slots.push_back({r.file,r.lo,r.hi-r.lo,used});used+=r.size();
            }
            GGML_ASSERT(used==plan236.used && used<=bk.mem_size);
        }else{
        ''')
rep(model,'size_t used = 0;\n        for (size_t i = 0; i < pf_ranges_tmp.size();)', 'for (size_t i = 0; i < pf_ranges_tmp.size();)')
before(model,'if (bk.slots.empty()) {','}\n        s236.planned+=used;\n        ')
after(model,'bk.cmd_id  = id;','\n            bk.owner236.take(block236::active,id);s236.sent+=used;')
after(model,'const int rc = sceKernelAprWaitCommandBuffer(pf_banks[b].cmd_id);','''
            auto &o236=pf_banks[b].owner236;
            GGML_ASSERT(o236.state==block236::Owner::reading && o236.id==pf_banks[b].cmd_id);
            o236.finish(o236.generation,pf_banks[b].cmd_id,rc==0);''')
# Point 7: a submitted wave remains owned until the DMA wait and CPU copies have completed.
after(model,'if (!rc13 && w.end>w.beg) {','''
            auto &owner=owners236[bank];owner.take(block236::active,out_id);
            active236[bank]=out_id;tokens236[bank]=owner.generation;''')
before(model,'ps5_ampr_cb & cb = cb_sync[bank];','GGML_ASSERT(owners236[bank].state==block236::Owner::free);\n        ')
after(model,'rc = sceKernelAprWaitCommandBuffer(w_ids[cur_bank]);','''
                    auto &o236=owners236[cur_bank];
                    active236[cur_bank]=INVALID_ID;
                    const bool valid236=o236.finish(tokens236[cur_bank],w_ids[cur_bank],rc==0);
                    if(!valid236 || o236.epoch!=block236::active){
                        if(!rc)rc=-1;
                        ++block236::stats().late;
                    }''')
before(model,'finish_wave_copy_locked(wi, cur_bank, rc, files);','owners236[cur_bank].state=block236::Owner::copying;\n                ')
after(model,'finish_wave_copy_locked(wi, cur_bank, rc, files);','\n                owners236[cur_bank].release();')
for a in ['prepare_and_submit_locked(reqs, n, files);','pending_reqs_tmp.assign(reqs, reqs + n);']:
    before(model,a,'''if(pending_async)throw std::logic_error("unfinished split APR");
        Scope236 cleanup236{this};
        ''')
after(model,'finish_waves_locked(reqs, files, next_pf_reqs, next_pf_n, nullptr, 0);','\n        cleanup236.ok=true;')
after(model,'pending_async = true;','\n        cleanup236.ok=true;')
before(model,'const bool cb_ran = finish_waves_locked(pending_reqs_tmp.data()', 'Scope236 cleanup236{this};\n        ')

rep(model,'pending_async = false;\n        return cb_ran;','pending_async = false;cleanup236.ok=true;\n        return cb_ran;')
# Points 5/8/42. Merge selected ranges only, bounded to a real bank and a measured slack ratio.
rep(model,'if (gap <= merge_gap && (cand_end - a_off) <= sync_bank_size) {','''const auto &cfg=block236::opt();
                const uint64_t extra=cfg.gap?16384:cfg.dense && j-i>=2 && ps5lm22::index()==1?
                    std::min<uint64_t>(512u<<10,(a_end-a_off)/8):merge_gap;
                if (block236::join(a_off,a_end,apr_items_tmp[j].a_off,cand_end,extra,sync_bank_size)) {
                    block236::stats().slack+=gap;''')

before(model,'chunks_tmp[w_end].buf_off = used;', '''if(block236::opt().shortwave && w_beg==0 && used>0 &&
                    used+chunks_tmp[w_end].a_len>(2u<<20))break;
                ''')
after(model,'copier.start(copy_threads);','\n        if(block236::opt().stripe)copier.stripe_bytes=128u*1024u;')
before(model,'copier.start(copy_threads);','if(block236::opt().two)copy_threads=2;\n        ')
rep(model,'total_bytes < 64u * 1024u','total_bytes < (block236::opt().small?256u:64u) * 1024u')
# Point 9. Never change incoming ids, per-position indices, masks or the anchor.
before(graph,'std::vector<llama_read_req> reqs((size_t) n_rows);','block236::Rows rows236;\n        ')
rep(graph,'reqs[i] = { file, offs + (uint64_t) id * row_bytes, row_bytes, table_data.data() + (size_t) i * row_bytes };',
    '''if(rows236.unique(id,size_t(i)))
                reqs.push_back({ file, offs + (uint64_t) id * row_bytes, row_bytes, table_data.data() + (size_t) i * row_bytes });''')
rep(graph,'std::vector<llama_read_req> reqs((size_t) n_rows);','std::vector<llama_read_req> reqs;reqs.reserve(n_rows);')
after(graph,'model->read_ranges(reqs.data(), reqs.size());','\n        rows236.restore(table_data.data(),row_bytes);')
before(ple,'miss_map.reserve(idx.size());','block236::Rows rows236;\n        ')
key='const size_t slot = ((uint64_t) (uint32_t) row_id * 2654435761ull) & (PLE_PLE_N_SLOTS - 1);'
rep(ple,key,'''size_t slot = ((uint64_t) (uint32_t) row_id * 2654435761ull) & (PLE_PLE_N_SLOTS - 1);
            if(block236::opt().ways){
                const size_t alt=slot^(PLE_PLE_N_SLOTS/2);
                if(g_ple_cache.keys[alt]==row_id || (g_ple_cache.keys[slot]>=0 &&
                   g_ple_cache.keys[slot]!=row_id && g_ple_cache.keys[alt]<0))slot=alt;
            }''',2)
rep(ple,'} else {\n                table_reqs.push_back({ file, offs + (uint64_t) row_id*row_size,','''} else if(rows236.unique(row_id,i)){
                if(g_ple_cache.keys[slot]>=0)++block236::stats().collisions;
                table_reqs.push_back({ file, offs + (uint64_t) row_id*row_size,''')
before(ple,'for (const auto & [i, row_id] : miss_map) {','rows236.restore(table_data.data(),row_size);\n            ')

# Match individual projections before merging physical reads. Otherwise a contiguous
# pair can hide a prefetched first expert and charge the whole request to sync.
for sym in ["src","ssrc"]:
    prefix="if (!reqs.empty() && reqs.back().file == "+sym+".file &&\n"
    rep(moe,prefix,"if (block236::opt().old && !reqs.empty() && reqs.back().file == "+sym+".file &&\n")
# 4: layers advertise gate+up (possibly fused), then down. Leave normal hint and Shadow gates intact.
a='pf_reqs.clear();\n                                for (size_t ip = 0; ip < ln.experts.size(); ++ip) {'
i=updates[moe].index(a,updates[moe].index('if (n_top > 0) {',updates[moe].index('Prefill GPU-compute overlap:')))
j=updates[moe].index('model.prefetch_ranges(pf_reqs.data(), pf_reqs.size());',i)
b=updates[moe][i:j]
rep(moe,b,'''pf_reqs.clear();
                                auto add236=[&](int k,size_t ip){
                                    const auto &src=ln.srcs[ip];
                                    const size_t bytes=ln.experts[ip]->nb[2];
                                    pf_reqs.push_back({src.file,src.offs+uint64_t(top_e[k])*bytes,bytes,nullptr});
                                };
                                size_t projections=ln.experts.size();
                                const auto &o236=block236::opt();
                                if(o236.old || o236.plain){
                                    for(size_t p=0;p<projections;++p)for(int k=0;k<n_top;++k)add236(k,p);
                                }else{
                                    size_t first=projections-(o236.pair && projections>1);
                                    for(int k=0;k<n_top;++k)for(size_t p=0;p<first;++p)add236(k,p);
                                    if(first<projections)for(int k=0;k<n_top;++k)add236(k,first);
                                }
                                ''')
# 6/44/45/46/47. Keep the original layout unless a bounded transfer was explicitly selected.
before(moe,'int32_t candidate(int c, int32_t il) const {',(ci/'policy.inc').read_text()+'\n    ')
before(moe,'const size_t  budget    = (size_t)', 'const size_t raw236 = (size_t) ((double) size*d.split/split_sum*g.host_bytes/d.host_bytes);\n            ')
rep(moe,'const size_t  budget    = (size_t) ((double) size*d.split/split_sum*g.host_bytes/d.host_bytes);','''size_t budget=raw236;
            if(block236::opt().shifted && devices.size()==1 && groups.size()==3 &&
               size==7680ULL*block236::MiB && groups[0].layers.size()==24 &&
               groups[1].layers.size()==8 && groups[2].layers.size()==8 &&
               groups[0].ref[0]->ne[2]==256 && groups[2].ref[0]->ne[2]==256){
                // Zero-sum transfer only for Swift's measured 24/8/8 partition.
                size_t donor=size_t(double(size)*groups[0].host_bytes/d.host_bytes);
                size_t give=96*block236::MiB;
                if(donor>=alloc_size(groups[0],256)+give){
                    if(&g==&groups[0])budget-=give;
                    if(&g==&groups[2])budget+=give;
                }
            }''')
after(moe,'g.lru.init(model.layers.size(), n_expert, g.n_slots);','''
            size_t stride236=0;for(auto *t:g.ref)stride236+=t->nb[2];
            g.lru.init236(int(model.layers.size()),int(g.layers.size()),stride236);
            if(ps5lm22::detail())ps5lm13::log("group236 layers=%zu size=%zu slots=%d min=%d cap=%zu alloc=%zu",
                g.layers.size(),stride236,g.n_slots,n_expert,budget,alloc_size(g,g.n_slots));''')
before(moe,'int32_t * slots = slot_map[il];','''GGML_ASSERT(inflight236.empty());
        phase_change236(il,n_tokens);
        const auto &policy=block236::opt();
        auto &diag236=block236::stats();
        ++diag236.count;
        if(policy.policy()||policy.trace){
            for(int e:uniq){
                const int key=make_key(il,e);
                if(heat236[key]<255)++heat236[key];
                if(phase236==1 && (policy.tail32||policy.tail128)){
                    if(heat236[key]>=2)horizon236[key]=1;
                }
                if(policy.forecast && horizon236[key]>=calls236[il] && horizon236[key])++diag236.matched;
            }
        }
        int32_t * slots236=slot_map[il];
        for(int e:uniq)if(slots236[e]<n_slots){
            const auto &x=state236[slots236[e]];
            GGML_ASSERT(!x.pending && x.key==make_key(il,e) && x.projection);
        }
        ''')
before(moe,'const size_t n_c = std::min(n_cpu(misses.size()), misses.size());','''if(policy.miss||policy.cost){
            double sample=policy.miss?double(misses.size()):double(delays236[il])*1048576.0/std::max<size_t>(1,bytes236);
            pressure236[il]=.875*pressure236[il]+.125*sample;
        }
        if(misses.empty())++diag236.hot;else if(n_hit)++diag236.partial;else ++diag236.cold;
        diag236.id_compact+=sizeof(uint32_t)*(1+misses.size());
        diag236.rows+=n_ids;diag236.same+=n_ids-uniq.size();
        if(policy.forecast && phase236!=1){
            // One-layer horizon, up to four recurrent residents. No prefetch and no CRF increment.
            unsigned keep=0;
            for(int e:uniq){
                int key=make_key(il,e);
                if(slots[e]<n_slots && heat236[key]>=2 && keep<4){
                    horizon236[key]=calls236[il]+unsigned(n_tokens);++keep;++diag236.probe;
                }
            }
        }
        ''')
rep(moe,'const int32_t s = victim(il);','''const auto stamp236=policy.trace?block236::us():0;
            const int32_t s = select236(il,is_prefill);
            if(stamp236)diag236.victim_us+=block236::us()-stamp236;''')
before(moe,'key_of[s] = key;','assign236(s,key,is_prefill);\n            ')
rep(moe,'if (is_prefill) {','if (is_prefill || (policy.admit && heat236[key]<2)) {')
# Synchronization before slot reassignment is still the backend visibility fence.
before(moe,'std::memcpy(ids.data(), sel_host, ggml_nbytes(sel));',"""block236::synchronized();
            const auto sync236=ggml_time_us();
            block236::stats().id_sync_us+=sync236-t_ids0;
            """)
after(moe,'std::memcpy(ids.data(), sel_host, ggml_nbytes(sel));','block236::stats().id_copy_us+=ggml_time_us()-sync236;')
before(moe,'ovl.active = false;\n            return true;','block236::submitted(ovl.bytes);\n            ')
after(moe,'prof.t_ids += ggml_time_us() - t_ids0;' ,'''
        block236::stats().id_us+=ggml_time_us()-t_ids0;
        block236::stats().id_B+=ggml_nbytes(sel);
        block236::depth=int(sel->src[0]->ne[1]);''')
after(moe,'prof.t_plan += ggml_time_us() - t_plan0;','''
        ++block236::routeGeneration;
        block236::missMap=uint64_t(il+1);
        for(auto &f:fills)block236::missMap=(block236::missMap*1099511628211ULL)^
             ((uint64_t(f.expert)<<32)|uint32_t(f.slot));
        if(g.lru.n_expert==256 && block236::opt().trace && ps5lm23::current && ps5lm23::owns(block236::active) &&
           unsigned(il)<64 && sel->src[0]->ne[1]>0 && sel->src[0]->ne[1]<=512){
            unsigned rows236[256]={};
            for(auto e:ids)++rows236[e];
            for(int e:g.lru.uniq){
                if(rows236[e]==1)++block236::stats().single;else ++block236::stats().multi;
            }
            block236::trace(il,int(l.ig),g.n_slots,n_used,ids,g.lru.misses,l.srcs,l.experts);
        }''')
before(moe,'const int64_t t_map0 = ggml_time_us();\n                void * dst_host = devices[g.id].direct_vram ?', '''g.lru.publish236(il,ovl.has_reqs?ggml_time_us()-t_fin0:0,l.experts.size());
                ''')
before(moe,'size_t bytes = on_disk ? read_fills(', 'const auto read236=ggml_time_us();\n        ')
before(moe,'// the next copy synchronizes the backend before it changes the slot map again','''g.lru.publish236(il,fills.empty()?0:ggml_time_us()-read236,l.experts.size());block236::submitted(bytes);
        ''')
# A split interrupted before B must complete its outstanding reads before any new plan.
before(moe,'// Phase-2 decode overlap: DO NOT synchronize GPU!', '''if(kind!=2 && ovl.active){
            ggml_backend_synchronize(backend);
            if(ovl.has_reqs)model.read_ranges_finish(nullptr,0,nullptr,0,nullptr,nullptr);
            auto &old236=layers[ovl.il];
            auto &lr236=groups[old236.ig].lru;
            lr236.epoch236=0;
            lr236.publish236(ovl.il,0,old236.experts.size());
            ovl.active=false;ggml_backend_set_skip_next_prefix(backend,false);
            ++block236::stats().late;
        }
        ''')
# Long FFN. Keep per-token expert order and do one reduction after the hit/miss join.
rep(graph,'const bool allow_overlap = (n_tokens <= 8 && down_exps_b == nullptr', '''auto swift236=[](const ggml_tensor *w){
            return !w || w->type==GGML_TYPE_IQ2_S || w->type==GGML_TYPE_IQ3_XXS || w->type==GGML_TYPE_IQ3_S;
        };
    const bool iq236=arch==LLM_ARCH_QWEN4EXP && loras->empty() && !weight_before_ffn &&
        down_exps && swift236(up_exps)&&swift236(gate_up_exps)&&swift236(gate_exps)&&swift236(down_exps);
    const char *max236=std::getenv("GGML_VK_MMV_ID_MAX_BATCH_IQ");
    const int bound236=max236 && std::atoi(max236)>0?std::min(64,std::atoi(max236)):64;
    const bool grouped236=iq236 && block236::opt().slice && bound236==64 && n_tokens<=256;
    const bool extended236=iq236 && block236::opt().overlap && n_tokens>8 && (n_tokens<=bound236||grouped236);
    const bool allow_overlap = ((n_tokens <= 8 || extended236) && down_exps_b == nullptr''')
rep(moe,'selected_experts->ne[1] <= 8 && cpu_map == nullptr &&','(selected_experts->ne[1] <= 8 || block236::opt().overlap) && cpu_map == nullptr &&')
rep(moe,'skip_zero_miss && fills.empty()','skip_zero_miss && fills.empty() && nt13<=8')
rep(moe,'const bool split_a_shadow1 = !verify_batch13 &&','const bool split_a_shadow1 = block236::depth==1 && !verify_batch13 &&')
rep(moe,'const bool split_a_shadow2 = !verify_batch13 &&','const bool split_a_shadow2 = block236::depth==1 && !verify_batch13 &&')
rep(graph,'auto build_experts = [&](ggml_tensor * cur, ggml_tensor * ids, ggml_tensor * mm_ids, bool cached) {','auto kernel236 = [&](ggml_tensor * cur, ggml_tensor * ids, ggml_tensor * mm_ids, bool cached) {')
before(graph,'// 2-phase APR-overlapped decode path:', '''auto build_experts = [&](ggml_tensor * x,ggml_tensor * ids,ggml_tensor * map,bool cached)->ggml_tensor* {
        if(!grouped236 || !cached || !map || n_tokens<=64 || x->ne[2]!=n_tokens ||
           ids->ne[1]!=n_tokens || map->ne[1]!=n_tokens)return kernel236(x,ids,map,cached);
        // Views slice the FFN only. The attention graph, slot lookup, GDN, and save boundary stay intact.
        ggml_tensor *acc=nullptr;
        for(int64_t a=0;a<n_tokens;a+=64){
            const int64_t n=std::min<int64_t>(64,n_tokens-a);
            auto part=[&](ggml_tensor *t){return ggml_view_2d(ctx0,t,t->ne[0],n,t->nb[1],a*t->nb[1]);};
            auto xx=ggml_view_3d(ctx0,x,x->ne[0],x->ne[1],n,x->nb[1],x->nb[2],a*x->nb[2]);
            auto y=kernel236(xx,part(ids),part(map),true);
            acc=acc?ggml_concat(ctx0,acc,y,2):y;
            ++block236::stats().slices;
        }
        return acc;
    };
    ''')
before(graph,'ggml_tensor * hit_out = reduce_weighted(hit_exp);','''if(extended236){
            ggml_build_forward_expand(gf,hit_exp);
            if(extra)ggml_build_forward_expand(gf,extra);
            auto slots=moe_cache->build_lookup_miss(*this,cache);
            auto miss=build_experts(cur,selected_experts,slots,true);
            auto total=reduce_weighted(ggml_add(ctx0,hit_exp,miss));
            if(extra){
                total=ggml_add(ctx0,total,extra);
                if(overlap_extra_fused)*overlap_extra_fused=true;
            }
            cb(total,"ffn_moe_out",il);ggml_build_forward_expand(gf,total);
            ++block236::stats().early;return total;
        }
        ''')

# Vulkan command ownership. Only use a command if the binding set is still the one recorded.
types='ggml/src/ggml-vulkan/ggml-vulkan-types.h'
updates[types]=(root/types).read_text()
after(types,'unsigned cause22 = 0;', '\n    uint64_t owner236=0,mask236=0,shape236=0;')
before(vk,'ctx->prerec_cgraph = cgraph;', '''ctx->owner236=block236::active;
    ctx->shape236=block236::signature(cgraph);
    ctx->mask236=block236::missMap^block236::routeGeneration^uint64_t(block236::depth);
    ''')
after(vk,'if (ctx->prerec_cgraph == cgraph &&','''
        ctx->owner236==block236::active && ctx->shape236==block236::signature(cgraph) &&
        (!block236::opt().overlap || ctx->mask236==(block236::missMap^block236::routeGeneration^uint64_t(block236::depth))) &&''')
after(vk,'const int64_t max_batch = no_direct_mm_id ? iq_max_batch : 8;', '''
    if(ps5lm23::current && no_direct_mm_id){
        auto &s236=block236::stats();
        if(ids->ne[1]<=max_batch)++s236.iq;else ++s236.other;
    }''')
with out.open('w') as f:
    for name,new in sorted(updates.items()):
        path=root/name
        previous=path.read_text() if path.exists() else ''
        if previous==new:raise ValueError(name)
        f.write(f'diff --git a/{name} b/{name}\n')
        if not previous:f.write('new file mode 100644\n')
        f.writelines(difflib.unified_diff(previous.splitlines(True),new.splitlines(True),
            'a/'+name if previous else '/dev/null','b/'+name))

