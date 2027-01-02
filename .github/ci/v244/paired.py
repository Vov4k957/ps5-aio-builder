"""Attach the optional paired index to its exact PMF entry under the same CRC."""
from lora.overlay import sub

def ssd(s):
    s='#include <fcntl.h>\n#include <unistd.h>\n'+s
    s=sub(s,'~SlotWrite() { std::remove(temp.c_str()); }','''mutable bool remove244=true;
    bool reserve244() const {
        const int fd=::open(temp.c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);
        if(fd<0){remove244=false;return false;}
        remove244=true;
        return ::close(fd)==0;
    }
    ~SlotWrite() { if(remove244)std::remove(temp.c_str()); }''')
    s=sub(s,'std::atomic<int> state{0};','bool retain244=false;\n    std::atomic<int> state{0};')
    s=sub(s,'if (meter) {','if (meter && !retain244) {')
    a='int64_t closest=INT64_MAX;'
    s=sub(s,a,a+'''
        int64_t stable244=-1;
        if(limit>=4 && resume>0 && final23::mode("PS5LM_PAIR_FINAL","guard244")){
            for(const auto &c:points){
                if(!c || c->n_tokens>resume || !c->ssd11)continue;
                auto &t=*c->ssd11;
                if(t.state.load()==1 && !t.cancelled() && t.sizes[0] && t.sizes[1] &&
                   t.n13==c->n_tokens && c->pos_min==c->pos_max && c->pos_max+1==t.n13)
                    stable244=std::max<int64_t>(stable244,t.n13);
            }
        }''')
    return sub(s,'if ((*i)->n_tokens==early ||','if ((*i)->n_tokens==stable244 || (*i)->n_tokens==early ||')

def server(s):
    s=sub(s,'ps5lm13::stats().task=slot.task->id;',
          'ltrial::prefix_hint.started.store(true);\n            ps5lm13::stats().task=slot.task->id;')
    # guard244 or an explicit warm request. Use the ordinary system save at
    # an earlier aligned boundary. Never submit a synthetic prompt or
    # treat a matching length as proof of token identity.
    original='const int64_t sys13=allow13 ? ps5lm13::boundary(user13,total9,sys_ckpt_min_tokens,origin10,stride10):0;'
    s=sub(s,original,original.replace('sys13=', 'full244=')+'''
                    int64_t sys13=full244;
                    const bool prefixAgent244=ltrial::trial.warm_prefix && package22 &&
                        slot.task->params.lora.empty() && slot.task->n_tokens_shared==0;
                    // latency.server uses this narrower guard for checkpoint coalescing.
                    const bool agent244=prefixAgent244 && ltrial::trial.persistent_agent;
                    if(full244>0 && (!ltrial::trial.test || prefixAgent244) && params_base.n_parallel==1 &&
                       slot.task->role17==ps5lm17::Role::chat && paired12() &&
                       (final23::mode("PS5LM_PAIR_FINAL","guard244") ||
                        (prefixAgent244 && ltrial::prefix_hint.armed.load() &&
                         final23::mode("PS5LM_PAIR_FINAL","base")))){
                        const int64_t gap244=params_base.checkpoint_min_step;
                        if(gap244>0 && stride10>0 && gap244%stride10==0){
                            const int64_t aligned244=full244-(full244-origin10)%gap244;
                            const auto shorter244=ps5lm13::boundary(aligned244,total9,sys_ckpt_min_tokens,origin10,stride10);
                            // A restored prefix must never be moved backwards to create a new one.
                            if(shorter244>=cached9 && shorter244>0 && shorter244<=full244 && shorter244<user13)
                                sys13=shorter244;
                        }
                        if(!slot.checked13)ps5lm13::log("prefix244 task=%d full=%lld planned=%lld gap=%lld",
                            slot.task->id,(long long)full244,(long long)sys13,(long long)gap244);
                    }''')
    # Do not change the legacy disk namespace or allow a trial to publish into it.
    a='params_base = params;'
    return '#include <filesystem>\n#include "ps5lm-final.h"\n'+sub(s,a,a+'''
        if(final23::mode("PS5LM_PAIR_FINAL","index244")){
            if(ltrial::trial.test || params_base.cache_disk_dir.empty() ||
               params_base.cache_disk_mib<=0 || params_base.n_parallel!=1 ||
               !params_base.speculative.has_dft() || params_base.n_ctx_checkpoints!=16)return false;
            params_base.cache_disk_dir=(std::filesystem::path(params_base.cache_disk_dir)/"paired244").string()+"/";
        }''')

def scheduler(s):
    # Keep only bounded metadata for the idle reader, never a slot or prompt.
    s='#include "ps5lm-lora1.hpp"\n'+s
    a='    SRV_INF("system cache: %zu prefix state(s) in %s for fp %s'
    s=sub(s,a,'    ltrial::prefix_hint.remember(entries);\n'+a)
    # The main format stays unchanged in all ordinary runs. In the opt-in
    # directory each serialized entry carries its own sorted paired tickets.
    s='#include "ps5lm-v13.h"\n#include "ps5lm-final.h"\n#include <map>\n'+s
    a='constexpr const char * kPmf1ManifestName = "ps5lm_ckpt_manifest.bin";'
    s=sub(s,a,a+'''
static bool index244(){return final23::mode("PS5LM_PAIR_FINAL","index244");}
static bool name244(const std::string &x){
    const std::string prefix="ps5lm_ckpt_v11_";
    if(x.size()<=prefix.size()+4||x.size()>prefix.size()+24||x.compare(0,prefix.size(),prefix)||
       x.compare(x.size()-4,4,".chk"))return false;
    return x.find_first_not_of("0123456789",prefix.size())==x.size()-4;
}''')
    a='bool server_prompt_cache::save_manifest(std::unordered_set<uint64_t> * persisted_ids) {'
    s=sub(s,a,a+'''
    std::vector<std::shared_ptr<ps5lm_ssd::Ticket>> retain244;
    const bool paired_index244=index244() || history_cap244>0;
    if(paired_index244)writer11.finish();''')
    s=s.replace('std::filesystem::remove(manifest_path, rm_ec);','''std::filesystem::remove(manifest_path, rm_ec);
        if(index244())std::filesystem::remove(manifest_path+".previous",rm_ec);''')
    a='pmf1_append_pod(payload, is_seq);\n        }'
    s=sub(s,a,a+'''
        if(paired_index244){
            std::vector<std::shared_ptr<ps5lm_ssd::Ticket>> row;
            int64_t last=0;
            const size_t cap=history_cap244 ? size_t(history_cap244) : size_t(16);
            if(!ss.has_mtmd && (index244() ? st->prompt.lora.empty() :
                    st->disk_is_seq_file && st->disk_size_tgt && st->disk_size_dft &&
                    !st->disk_ckpt_size && ltrial::trial.valid_list(st->prompt.lora)))
            for(const auto &p:st->prompt.checkpoints){
                if(!p || !p->ssd11 || row.size()>=cap)continue;
                const auto &t=p->ssd11;
                if(t->state.load()!=1 || t->cancelled() || !t->owns_file || t->meter!=writer11.meter ||
                   !t->hash || !t->sizes[0] || !t->sizes[1] ||
                   t->n13<=last || t->n13!=p->n_tokens || t->n13>int64_t(st->prompt.tokens.size()) ||
                   p->pos_min!=p->pos_max || int64_t(p->pos_max)+1!=t->n13 ||
                   !name244(std::filesystem::path(t->path).filename().string()))continue;
                std::error_code err;
                if(!std::filesystem::is_regular_file(std::filesystem::symlink_status(t->path,err)) ||
                   std::filesystem::file_size(t->path,err)!=t->bytes() || err)continue;
                row.push_back(t);last=t->n13;
            }
            pmf1_append_pod(payload,uint32_t(row.size()));
            for(const auto &t:row){
                pmf1_append_str(payload,std::filesystem::path(t->path).filename().string());
                pmf1_append_pod(payload,int64_t(t->n13));
                for(auto bytes:t->sizes)pmf1_append_pod(payload,uint64_t(bytes));
                pmf1_append_pod(payload,t->hash);
                retain244.push_back(t);
            }
        }''')
    s=sub(s,'hdr.next_disk_id  = next_disk_id;', '''if(index244())hdr.version=244;
    else if(history_cap244)hdr.version=245;
    if(payload.size()>(64u<<20)-sizeof(hdr)-4)return false;
    hdr.next_disk_id  = next_disk_id;''')
    # Keep the previous metadata only, never assume its referenced files survived.
    a='if (!writer.open(manifest_path)) {'
    s=sub(s,a,'''if(paired_index244 && !manifest_recovered244){
        std::error_code ec;
        auto prev=manifest_path+".previous",temp=prev+".part";
        if(std::filesystem::is_regular_file(manifest_path,ec)){
            std::filesystem::copy_file(manifest_path,temp,std::filesystem::copy_options::overwrite_existing,ec);
            if(ec||std::rename(temp.c_str(),prev.c_str()))return false;
        }
    }
    '''+a)
    a='metrics_.bytes_written.fetch_add(image.size(), std::memory_order_relaxed);'
    s=sub(s,a,'''manifest_recovered244=false; // writer.finish() committed the primary
    if(paired_index244){
        for(auto &t:retain244)t->retain244=true;
        ps5lm13::log("index244 save=1 entries=%zu paired=%zu bytes=%zu",ser_states.size(),retain244.size(),image.size());
    }
    '''+a)
    k='bool server_prompt_cache::load_manifest(std::unordered_set<std::string> & keep_files) {'
    i=s.index(k)
    front,s=s[:i],s[i:]
    a='const std::string manifest_path = (std::filesystem::path(disk_dir) / kPmf1ManifestName).string();'
    s=sub(s,a,'''const auto original244=(std::filesystem::path(disk_dir) / kPmf1ManifestName).string();
    auto read244=[&](const std::string &manifest_path)->bool{
    std::map<std::string,std::shared_ptr<ps5lm_ssd::Ticket>> cache244;
    std::map<const ps5lm_ssd::Ticket *,const server_tokens *> owners244;
    uint64_t total244=0;''')
    # A rejected manifest can share incremental files with the fallback.
    # Dropping its temporary file table must never enqueue those paths.
    a='ref->defer_queue = &unlink_queue;'
    s=sub(s,a,'ref->keep_on_destroy = true;\n        '+a)
    s=sub(s,'keep_files.insert(kPmf1ManifestName);',
          'keep_files.insert(std::filesystem::path(manifest_path).filename().string());')
    # Existing base/guard snapshots have no per-entry rows. They remain
    # readable. Never accept an experimental index in the regular directory.
    s=sub(s,'hdr.version != 1 ||','''(index244() ? hdr.version!=244 :
            (hdr.version!=1 && !(history_cap244 && hdr.version==245))) ||
        !hdr.next_disk_id || hdr.next_disk_id==UINT64_MAX ||''')
    a='if (entry_ok) {\n            st.id = next_state_id_++;'
    s=sub(s,a,'''if(hdr.version==244 || hdr.version==245){
            uint32_t count=0;
            if(!cur.read_pod(count)||count>16||(count && (has_mtmd ||
               (hdr.version==244 ? n_lora_refs!=0 :
                   !st.disk_is_seq_file || !st.disk_size_tgt || !st.disk_size_dft ||
                   st.disk_ckpt_size || !ltrial::trial.valid_list(st.prompt.lora)))))return false;
            int64_t last=0;
            for(uint32_t j=0;j<count;++j){
                std::string base;
                int64_t n=0;uint64_t sizes[3]{},hash=0,bytes=0;
                if(!cur.read_str(base,64)||!name244(base)||!cur.read_pod(n)||n<=last||
                   n>int64_t(st.prompt.tokens.size())||n>INT32_MAX)return false;
                last=n;
                for(auto &size:sizes){
                    if(!cur.read_pod(size)||size>uint64_t(limit_disk_size)-bytes)return false;
                    bytes+=size;
                }
                if(!sizes[0]||!sizes[1]||sizes[1]>ps5lm_pair::max_draft_bytes ||
                   !cur.read_pod(hash)||!hash)return false;
                if(!entry_ok || (history_cap244 && count-j>uint32_t(history_cap244)))continue;
                // Only names allocated before this publication can be owned.
                const auto digits=base.substr(sizeof("ps5lm_ckpt_v11_")-1,
                    base.size()-(sizeof("ps5lm_ckpt_v11_")-1)-4);
                const auto cursor=std::to_string(hdr.next_disk_id);
                if(digits.front()=='0' || digits.size()>cursor.size() ||
                   (digits.size()==cursor.size() && digits>=cursor))return false;
                const auto file=(std::filesystem::path(disk_dir)/base).string();
                std::error_code err;
                if(!std::filesystem::is_regular_file(std::filesystem::symlink_status(file,err))||
                   std::filesystem::file_size(file,err)!=bytes||err)continue;
                auto &t=cache244[base];
                if(!t){
                    if(bytes>uint64_t(limit_disk_size)-total244)return false;
                    total244+=bytes;t=std::make_shared<ps5lm_ssd::Ticket>();
                    t->n13=n;t->hash=hash;t->path=file;t->task13=-1;
                    for(int k=0;k<3;++k)t->sizes[k]=size_t(sizes[k]);
                    t->state.store(1);
                }else{
                    if(t->hash!=hash||t->n13!=n||t->sizes[0]!=sizes[0]||
                       t->sizes[1]!=sizes[1]||t->sizes[2]!=sizes[2])return false;
                    const auto owner=owners244.find(t.get());
                    if(owner==owners244.end() ||
                       owner->second->get_common_prefix(st.prompt.tokens)<n)return false;
                }
                auto p=std::make_shared<common_prompt_checkpoint>();
                p->n_tokens=n;p->pos_min=p->pos_max=int32_t(n-1);p->id_task=-1;
                p->pinned=false;p->ssd11=t;
                st.prompt.checkpoints.push_back(p);
            }
        }
        '''+a)
    # List nodes have stable addresses. A shared file can only represent
    # the exact same token prefix in every referencing conversation.
    a='loaded_states.push_back(std::move(st));'
    s=sub(s,a,a+'''
            const auto &saved=loaded_states.back().prompt;
            for(const auto &cp:saved.checkpoints)
                if(cp && cp->ssd11)owners244.emplace(cp->ssd11.get(),&saved.tokens);''')
    # Attach ownership only after the complete manifest, all sizes and CRC
    # have been checked. Existing read path checks the combined content hash.
    a='states = std::move(loaded_states);'
    s=sub(s,a,'''for(const auto &ref:file_table)
            if(ref.use_count()>1)ref->keep_on_destroy=false;
        if(hdr.version==244 || hdr.version==245){
            for(auto &kv:cache244){
                keep_files.insert(kv.first);
                kv.second->owns_file=true;
                kv.second->meter=writer11.meter;
                writer11.meter->fetch_add(kv.second->bytes());
            }
            ps5lm13::log("index244 save=0 previous=%d entries=%zu paired=%zu bytes=%llu",
                int(manifest_path!=original244),loaded_states.size(),cache244.size(),(unsigned long long)total244);
        }
        '''+a)
    a='states.size(), next_disk_id);\n    return true;\n}'
    s=sub(s,a,'''states.size(), next_disk_id);
    // Explicit clear removes the backup first. A parsed index with no
    // surviving entries must not hide a usable previous generation.
    return !states.empty() || (!index244() && !history_cap244);
    };
    if(read244(original244))return true;
    if(!index244() && !history_cap244)return false;
    keep_files.clear();
    auto previous244=original244+".previous";
    if(!read244(previous244)){
        ps5lm13::log("index244 save=0 miss=1 recompute=1");return false;
    }
    // The sweep keeps the selected filename. Even if removing the rejected
    // primary fails, never rotate it over the only usable index.
    manifest_recovered244=true;
    return true;
}''')
    return front+s
