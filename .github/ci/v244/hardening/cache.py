"""Lock cache reuse to the installed model, selected modules and live adapters."""
from pathlib import Path
from edit import once
import persistence


def identity(s):
    # Receipt formats are reserved for explicit Full.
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
    a='template<class H> class Early {'
    s=once(s,a,Path(__file__).with_name('fast68.inc').read_text()+'\n'+a)
    s=once(s,'    U start_us=0,end_us=0,wait_us=0;', '    Launch68<H> launch;\n    U start_us=0,end_us=0,wait_us=0;')
    s=once(s,'    std::vector<Row> old,now(parts.size());','    std::vector<Row> now(parts.size());')
    s=once(s,'        if(!s.hashed && old.size()==now.size())s.stored=true;\n        else if(', '        if(')
    # No miss, unreliable clock, absent seal or malformed index can reach a
    # stream on the ordinary path. Full never consumes a disk receipt either.
    s=once(s,'s.reason="stat";std::remove(path.c_str());','s.reason="stat";if(full)std::remove(path.c_str());')
    start=s.index('    const bool hit=!packaged')
    end=s.index('    t=clock_us();\n    for(size_t i=0;i<now.size();i++){\n        Row again',start)
    if 'pair2311<H>' not in s[start:end] or 'stream<H>' not in s[start:end]:
        raise ValueError('review legacy identity streams')
    # One check before both modes. Ordinary already hashes id in ordinary.inc.
    # Only Full's old aggregate needs the separate combined-title namespace.
    pre='    combined.update(pre,sizeof pre);'
    tail=once(s[end:],pre,pre+'''
    if(packaged && klein68)combined.update(id.data(),id.size());''')
    gate='''    const char *klein68=std::getenv("PS5LM_KLEIN_PACK");
    if(packaged && klein68 && (!s.marked || id!=klein68)){
        s.reason="package_changed";return s;
    }
'''
    s=s[:start]+gate+Path(__file__).with_name('ordinary.inc').read_text()+'''    if(std::remove(path.c_str())&&errno!=ENOENT){s.reason="invalidate";return s;}
    s.reason="full";
    s.meta_us=clock_us()-t;t=clock_us();
    for(size_t i=0;i<now.size();++i){
        auto &r=now[i];
        const int use=early?early->launch.lookup(parts[i],r,id,mode):0;
        if(use<0){s.reason="scan_changed";return s;}
        if(use>0){
            ++early->launch.joined_files;early->launch.joined_bytes+=r.bytes;
            continue;
        }
        if(!stream<H>(parts[i],r,overlap)){s.reason="read";return s;}
        ++s.hashed;s.bytes+=r.bytes;
    }
    s.hash_us=clock_us()-t;
'''+tail
    return '#include <cstdlib>\n#include <random>\n#include "ps5lm-weights244.hpp"\n'+s


def package(s):
    a = 'const auto stamp=hash("swift-main-v1:"+inventory.seal+":"+hash(name)+":"+'
    s = once(s,a,'''std::string sampled244;
    if(!weights244::pages(name,m.bytes,sampled244))return false;
    if(layout.iq4()||layout.xl()){
        std::string table_pages244;
        if(!weights244::pages(ple,uint64_t(table.st_size),table_pages244))return false;
        table_stamp+=":"+hash(table_pages244);
    }
    const auto stamp=hash("swift-main-v2:"+inventory.seal+":"+hash(sampled244)+":"+hash(name)+":"+''')
    return '''#include "../../third_party/llama.cpp/tools/server/server-disk-io.h"
#include "../../third_party/llama.cpp/tools/server/ps5lm-identity232.hpp"
'''+s


def server(s):
    s = persistence.idle(s)
    s=once(s,'        package22=0;', '''        package22=0;
        sd2::bus.observe_generation6(0,nullptr);''')
    s=once(s,'        package22=h.checksum()|1ULL;', '''        package22=h.checksum()|1ULL;
        if(ok && !full232 && pkg2311.id && result232.marked && result232.trusted){
            sd2::bus.observe_generation6(pkg2311.id,[]()->sd2::U{return package_info2311().id;});
        }''')
    a='        const char *mode2312=std::getenv("PS5LM_FILE_CHECK");'
    # The previous speculative pair reader was itself a full scan.
    start=s.index(a)
    end=s.index('        if (callback_state)',start)
    if s[start:end].count('early2312.start(')!=1:
        raise ValueError('review startup workers')
    s=s[:start]+a+'''
        if(expert244::integrated){
            if(!part2312||!count2312||std::strcmp(count2312,"2"))return false;
            std::vector<identity232::Part> active68{{params_base.model.path,1,0},{part2312,2,1}};
            if(has_draft||ltrial::trial.spine)active68.push_back({params_base.speculative.draft.mparams.path,3,0});
            if(!params_base.mmproj.path.empty())active68.push_back({params_base.mmproj.path,4,0});
            if(!early2312.launch.prepare(active68,root2313(),disk_fast_hasher::active_mode_tag(),
                                        mode2312&&!std::strcmp(mode2312,"Полный")))return false;
        }
'''+s[end:]
    # Don't mistake the archive tag for an install generation. Use the
    # existing app.pkg + app.json observation even when the tag is present.
    s=once(s,'''            const auto marker=identity232::marker(root2313());
            if(!marker.empty())return {identity232::digest<disk_fast_hasher>(marker.data(),marker.size()),
                                       false,"pack_id",0};
''','')
    s=once(s,'    Package2311 earlyPackage2312;','')
    s=once(s,'early && early->start_us?earlyPackage2312:package_info2311()', 'package_info2311()')
    s=once(s,'if(!stable2311)std::remove(hashes2313);','if(full232&&!stable2311)std::remove(hashes2313);')
    s=once(s,'if(ok)observe_package2311(pkg2311,h.checksum());','''if(ok && full232)observe_package2311(pkg2311,h.checksum());
        if(ok && !full232){
            const bool portable=pkg2311.id && result232.marked && result232.trusted;
            const uint64_t generation=portable?pkg2311.id:identity232::local_generation();
            const uint64_t scope[]={uint64_t(portable),generation};
            h.update(scope,sizeof scope);
            ps5lm13::log("ordinary68 identity=package_sample full_digest=0 kv_cross_boot=%d",int(portable));
        }''')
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
