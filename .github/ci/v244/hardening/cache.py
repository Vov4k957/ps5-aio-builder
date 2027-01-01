"""Lock cache reuse to the installed model, selected modules and live adapters."""
from pathlib import Path
from edit import once
import persistence


def identity(s):
    # Upgrade both receipt formats. Do not change the aggregate (paths and
    # full digests) for unchanged weights or invalidate the user's slots.
    for old,new in (
        ('0x5053354841534803ull','0x5053354841534804ull'),
        ('0x5053354841534813ull','0x5053354841534814ull'),
        ('hash,changed=0,change_ns=0;', 'hash,changed=0,change_ns=0,sample244=0;'),
        ('sizeof(Row)==11*sizeof(U)','sizeof(Row)==12*sizeof(U)'),
        ('a.change_ns==b.change_ns;', 'a.change_ns==b.change_ns && a.sample244==b.sample244;'),
        ('template<class H> bool inspect(', 'template<class H> bool metadata244('),
    ):
        s = once(s,old,new)
    a = 'constexpr U sealed_schema='
    s = once(s,a,'''template<class H> bool inspect(const Part&p,Row&r,Report report=nullptr,bool after=false){
    if(!metadata244<H>(p,r,report,after))return false;
    std::string pages;
    if(!weights244::pages(p.path,r.bytes,pages)){
        if(report)report(r,after?"after":"before","sample",0);
        return false;
    }
    r.sample244=digest<H>(pages.data(),pages.size());
    return true;
}
'''+a)
    # A title remount can change st_dev. Require a real package-relative
    # inode and reject conflicting change metadata across mounts. Inside one
    # launch same() still checks the device. Zero clocks grant no cache hit.
    s = once(s,'return std::string(id+8,32);',
             '''const std::string tag(id+8,32);
    return tag.find_first_not_of('0')==std::string::npos ? std::string{} : tag;''')
    s = once(s,'x.path!=y.path || x.bytes!=y.bytes',
             '''x.path!=y.path || x.bytes!=y.bytes ||
           !x.inode || x.inode==UINT64_MAX || x.inode!=y.inode ||
           x.changed!=y.changed || x.change_ns!=y.change_ns ||
           x.seconds!=y.seconds || x.nanos!=y.nanos || x.sample244!=y.sample244''')
    # A sealed PKG may have one extra trailing projector. Compare every
    # shared row with the exact same predicate as a regular package hit.
    s = once(s, '''inline bool matches(const std::vector<Row>&a,const std::vector<Row>&b){
    if(a.size()!=b.size())return false;''', '''inline bool matches(const std::vector<Row>&a,const std::vector<Row>&b,bool extra_projector=false){
    if(extra_projector){
        if(a.empty() || b.size()!=a.size()+1 || a.back().role>=4 ||
           b.back().role!=4 || b.back().index!=0)return false;
    }else if(a.size()!=b.size())return false;''')
    # align_draft may shift old, so resolve a projector-only change first.
    # On removal keep the richer receipt, but combine only active rows.
    s = once(s, '''    const auto delta=verified && !exact ? align_draft(now,old) : DraftDelta::none;
    const bool extend=delta==DraftDelta::added;
    s.sealed=exact || delta==DraftDelta::removed;''', '''    const bool projector_add=verified && matches(old,now,true);
    const bool projector_off=verified && matches(now,old,true);
    const auto delta=verified && !exact && !projector_add && !projector_off
        ? align_draft(now,old) : DraftDelta::none;
    const bool extend=projector_add || delta==DraftDelta::added;
    s.sealed=exact || projector_off || delta==DraftDelta::removed;''')
    s = once(s, 'full?"full":extend?"draft_add":', '''full?"full":projector_add?"projector_add":projector_off?"projector_off":
        extend?"draft_add":''')
    s = once(s, '(extend && r.role!=3)', '(extend && r.role!=(projector_add?4:3))')
    # Keep disk hits and their format. Accept a full current-process physical
    # pass in place of stream(), never as a weaker matches() predicate.
    a='template<class H> class Early {'
    s=once(s,a,(Path(__file__).with_name('fast68.inc').read_text()+'\n'+a))
    s=once(s,'    U start_us=0,end_us=0,wait_us=0;', '    Launch68<H> launch;\n    U start_us=0,end_us=0,wait_us=0;')
    a='    const bool need_pair=!s.sealed && !extend && !full && !s.trusted;'
    s=once(s,a,'''    std::vector<unsigned char> fed(now.size());
    if(early)for(size_t i=0;i<now.size();++i){
        const int use=early->launch.lookup(parts[i],now[i],id,mode);
        if(use<0){s.reason="scan_changed";std::remove(path.c_str());return s;}
        fed[i]=use>0;
    }
    const bool need_pair=!s.sealed && !extend && !full && !s.trusted &&
                         !fed[0] && (fed.size()<2||!fed[1]);''')
    a='            r.hash=old[i].hash;++s.reused;continue;'
    s=once(s,a,'''            if(fed[i]&&r.hash!=old[i].hash){
                s.reason="scan_conflict";std::remove(path.c_str());return s;
            }
'''+a)
    a='        bool read_ok=false;'
    s=once(s,a,'''        if(fed[i]){
            ++early->launch.joined_files;early->launch.joined_bytes+=r.bytes;
            continue;
        }
'''+a)
    return '#include "ps5lm-weights244.hpp"\n'+s


def package(s):
    # The package scanner runs before the server. Invalidate its independent
    # verification receipts too, including the canonical Swift hash receipt.
    a = 'const auto key=hash(seal+":"+std::to_string(st.st_size)'
    s = once(s,a,'''std::string sampled244;
        if(!weights244::pages(path,uint64_t(st.st_size),sampled244))return {};
        samples.append(sampled244);
        '''+a)
    a = 'const auto stamp=hash("swift-main-v1:"+inventory.seal+":"+hash(name)+":"+'
    s = once(s,a,'''std::string sampled244;
    if(!weights244::pages(name,m.bytes,sampled244))return false;
    if(layout.iq4()||layout.xl()){
        std::string table_pages244;
        if(!weights244::pages(ple,uint64_t(table.st_size),table_pages244))return false;
        table_stamp+=":"+hash(table_pages244);
    }
    const auto stamp=hash("swift-main-v2:"+inventory.seal+":"+hash(sampled244)+":"+hash(name)+":"+''')
    # Never bind an adapter to a persisted KV state on a sampled hash alone.
    # A fresh inventory has no previous hash table, so this is a full SHA.
    s = once(s,'bool full_scan=false;', '''bool full_scan=false;
    std::vector<std::string> reused_paths244;''')
    s = once(s,'return after[key]=it->second;', '''reused_paths244.push_back(path);
            return after[key]=it->second;''')
    a = 'if(!trial.select(s,on))return false;'
    s = once(s,a,a+'''
    if(!full && !trial.adapters.empty()){
        Inventory check;
        const auto &reused244=inventory.reused_paths244;
        for(size_t i=0;i<modules.size();++i){
            const auto &m=modules[i];
            if(m.draft || !get(s,i) ||
               std::find(reused244.begin(),reused244.end(),m.path)==reused244.end())continue;
            struct stat st{};
            if(::stat(m.path.c_str(),&st) || !S_ISREG(st.st_mode) ||
               st.st_size<24 || uint64_t(st.st_size)!=m.bytes ||
               check.fingerprint(m.path,st)!=m.sha)return false;
        }
        inventory.bind_bytes+=check.scan_bytes;
    }''')
    return '''#include "../../third_party/llama.cpp/tools/server/server-disk-io.h"
#include "../../third_party/llama.cpp/tools/server/ps5lm-identity232.hpp"
'''+s


def server(s):
    s = persistence.idle(s)
    a='        const char *mode2312=std::getenv("PS5LM_FILE_CHECK");'
    s=once(s,a,a+'''
        if(expert244::integrated){
            if(!part2312||!count2312||std::strcmp(count2312,"2"))return false;
            std::vector<identity232::Part> active68{{params_base.model.path,1,0},{part2312,2,1}};
            if(has_draft||ltrial::trial.spine)active68.push_back({params_base.speculative.draft.mparams.path,3,0});
            if(!params_base.mmproj.path.empty())active68.push_back({params_base.mmproj.path,4,0});
            if(!early2312.launch.prepare(active68,root2313(),hashes2313,disk_fast_hasher::active_mode_tag(),
                                        !mode2312||std::strcmp(mode2312,"Быстрый")))return false;
        }''')
    s=once(s,'if(!identity232::cached<disk_fast_hasher>', 'if(!early2312.launch.pair_ready && !identity232::cached<disk_fast_hasher>')
    a='        identity22(&early2312);'
    s=once(s,'        llama_init = common_init_from_params(params_base);',
           '        const auto load68=ps5lm13::us();\n        llama_init = common_init_from_params(params_base);')
    s=once(s,a,'''        ps5lm13::log("fast68 load_setup_us=%llu", (unsigned long long)(ps5lm13::us()-load68));
'''+a)
    a='        const int draft232=ctx_dft ?'
    s=once(s,a,'''        if(early)ps5lm13::log("fast68 pre_us=%llu pre_bytes=%llu fused=%llu fused_bytes=%llu extra_bytes=%llu",
            (unsigned long long)early->launch.pre_us,(unsigned long long)early->launch.pre_bytes,
            (unsigned long long)early->launch.joined_files,(unsigned long long)early->launch.joined_bytes,
            (unsigned long long)result232.bytes);
'''+a)
    s = once(s,'params_base.cache_disk_dir, params_base.cache_disk_mib, &fp);',
             '''params_base.cache_disk_dir, params_base.cache_disk_mib, &fp, params_base.lora_adapters,
                paired12() && package22 && ltrial::trial.saved_dflash && params_base.n_parallel==1 &&
                llama_state_seq_park_is_compact(ctx_tgt) && params_base.cache_disk_mib>0 &&
                (final23::mode("PS5LM_PAIR_FINAL","base") || final23::mode("PS5LM_PAIR_FINAL","guard244"))
                    ? params_base.n_ctx_checkpoints : 0);''')
    # Only a frozen, isolated trial may publish a prefix using active LoRA.
    # The ordinary base path remains adapter-free. aLoRA and steered requests
    # can have different state for the same token prefix.
    a = '    void save_sys_anchor(server_slot & slot, const int64_t n_tokens_cur) {'
    s = once(s,a,'''    static bool prefix_profile244(const server_slot &slot) {
        if (!slot.task || !slot.task->params.lora.empty() ||
            slot.task->params.introspect.want_interventions() ||
            slot.alora_invocation_start >= 0) return false;
        const auto &t=ltrial::trial;
        if (!t.test) return slot.lora.empty() && slot.prompt.lora.empty();
        return !t.root.empty() && t.same(slot.lora,slot.prompt.lora);
    }

'''+a+'''
        if (!prefix_profile244(slot)) return;''')
    for old,new in (
        ('task.n_tokens_shared==0 && get_task_lora(task).empty() && task.type==SERVER_TASK_TYPE_COMPLETION',
         '''task.n_tokens_shared==0 && task.params.lora.empty() && !task.params.introspect.want_interventions() &&
            ltrial::trial.valid_list(get_task_lora(task)) && task.type==SERVER_TASK_TYPE_COMPLETION'''),
        ('void recovery13(server_slot & slot,int64_t n) {',
         'void recovery13(server_slot & slot,int64_t n) {\n        if (!prefix_profile244(slot)) return;'),
        ('sys_boundary && sys_cache && !near_boundary', 'sys_boundary && sys_cache && prefix_profile244(slot) && !near_boundary'),
        ('!slot.task->is_stateless() && slot.lora.empty() && slot.can_split()',
         '!slot.task->is_stateless() && prefix_profile244(slot) && slot.can_split()'),
        ('!slot.task->is_stateless() && slot.lora.empty()) {',
         '!slot.task->is_stateless() && prefix_profile244(slot)) {'),
        ('slot.lora.empty() ? sys_cache->find(slot.task->tokens)', 'prefix_profile244(slot) ? sys_cache->find(slot.task->tokens)'),
    ):
        s = once(s,old,new)
    # A failed compute must be marked aborted before release can save KV.
    return once(s,'send_error(slot, err);','slot.aborted13=true;\n                            send_error(slot, err);')


LIVE = 'const std::vector<common_adapter_lora_info> &live244'
LOAD = 'load_manifest(std::unordered_set<std::string> & keep_files)'


def header(s):
    s = persistence.header(s)
    s = once(s,'const pmf1_fingerprint * manifest_fp = nullptr);',
             'const pmf1_fingerprint * manifest_fp = nullptr,\n                        '+LIVE+' = {}, int history_cap = 0);')
    s = once(s, 'bool preview232=false;', 'int history_cap244=0;\n    bool preview232=false;')
    return once(s,LOAD,LOAD[:-1]+', '+LIVE+')')


def scheduler(s):
    s = persistence.scheduler(s)
    s = once(s,'const pmf1_fingerprint * manifest_fp) {',
             'const pmf1_fingerprint * manifest_fp, '+LIVE+''', int history_cap) {
    history_cap244 = history_cap>=4 && history_cap<=16 ? history_cap : 0;''')
    s = once(s,LOAD,LOAD[:-1]+', '+LIVE+')')
    s = once(s,'load_manifest(keep_files);','load_manifest(keep_files,live244);')
    a = 'for (const auto * st : disk_states) {\n        serialized_state ss;'
    s = once(s,a,'''for (const auto * st : disk_states) {
        if (!ltrial::trial.valid_list(st->prompt.lora)) continue;
        serialized_state ss;''')
    # PMF1 stores only paths and scales. Never compare a pointer from disk or
    # relax are_lora_equal. Bind each reference by ordinal after CRC + fp,
    # within the constructor only. Also covers the .previous read on index244.
    a = '    std::vector<common_adapter_lora_info> lora_table(n_loras);'
    if s.index('hdr.fp != manifest_fp_') >= s.index(a):
        raise ValueError('PMF fingerprint must precede adapter binding')
    s = once(s,a,'''    const auto &profile244=ltrial::trial;
    if(n_loras!=live244.size() || !profile244.valid_list(live244) ||
       (n_loras && (!profile244.test || profile244.root.empty())))return false;
'''+a)
    a = '        for (uint32_t li = 0; li < n_lora_refs; ++li) {'
    s = once(s,a,'        if (n_lora_refs!=live244.size())return false;\n'+a)
    s = once(s,'st.prompt.lora.push_back(lora_table[idx]);','''const auto &saved244=lora_table[idx];
            const auto &active244=live244[li];
            if(saved244.path!=active244.path || saved244.scale!=active244.scale)return false;
            st.prompt.lora.push_back(active244);''')
    return s
