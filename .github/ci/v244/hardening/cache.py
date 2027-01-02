"""Lock cache reuse to the installed model, selected modules and live adapters."""
from pathlib import Path
from edit import once
import persistence


def identity(s):
    # Preserve the pinned ABI for Part/Row, stat checks and marker grammar.
    # Do not emit the legacy receipt index, streamers or background worker.
    head=s[s.index('#pragma once'):s.index('constexpr U sealed_schema=')]
    members=s[s.index('inline std::string marker('):s.index('template<class H> U check(')]
    if 'template<class H> bool inspect(' not in head or 'inline bool member(' not in members:
        raise ValueError('review native identity helpers')
    members=once(members,'    return std::string(id+8,32);',
                 "    return std::string(id+8,32)==std::string(32,'0') ? std::string{} : std::string(id+8,32);")
    return ('#include <random>\n#include "ps5lm-weights244.hpp"\n'+head+members+
            Path(__file__).with_name('fast68.inc').read_text()+
            Path(__file__).with_name('ordinary.inc').read_text()+'}\n')


def package(s):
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
    s=s[:start]+'''
        early2312.installation=package_info2311().id;
        if(expert244::integrated){
            if(!part2312||!count2312||std::strcmp(count2312,"2"))return false;
            std::vector<identity232::Part> active68{{params_base.model.path,1,0},{part2312,2,1}};
            if(has_draft||ltrial::trial.spine)active68.push_back({params_base.speculative.draft.mparams.path,3,0});
            if(!params_base.mmproj.path.empty())active68.push_back({params_base.mmproj.path,4,0});
            if(!early2312.launch.prepare(active68,root2313()))return false;
        }
'''+s[end:]
    # Direct has no verification mode. An inherited Full flag must never
    # start the old foreground reader or speculative pair hasher.
    start=s.index('        const auto *choice232=')
    end=s.index('        const auto pkg2311=',start)
    s=s[:start]+'        constexpr bool full232=false;\n'+s[end:]
    start=s.index('identity232::identify(files232,hashes2313,')
    end=s.index('            [](const identity232::Row&',start)
    s=s[:start]+'identity232::identify(files232,h,\n'+s[end:]
    start=s.index('            early->join();')
    end=s.index('        const auto post2311=',start)
    s=s[:s.rindex('        if(early)',0,start)]+s[end:]
    start=s.index('            auto hash_file_identity =')
    end=s.index('            };',start)
    if 'head(65536)' not in s[start:end]:raise ValueError('review legacy file sampling')
    s=s[:start]+'''            auto hash_file_identity = [this](const std::string &path,disk_fast_hasher &h) {
                const auto scope=identity22();
                h.update(&scope,sizeof scope);
                h.update(path.data(),path.size());
'''+s[end:]
    # Don't mistake the archive tag for an install generation. Use the
    # existing app.pkg + app.json observation even when the tag is present.
    s=once(s,'''            const auto marker=identity232::marker(root2313());
            if(!marker.empty())return {identity232::digest<disk_fast_hasher>(marker.data(),marker.size()),
                                       false,"pack_id",0};
''','')
    s=once(s,'    Package2311 earlyPackage2312;','')
    s=once(s,'early && early->start_us?earlyPackage2312:package_info2311()', 'package_info2311()')
    s=once(s,'if(!stable2311)std::remove(hashes2313);','')
    s=once(s,'const bool stable2311=pkg2311.id==post2311.id &&',
           'const bool stable2311=early && early->installation==pkg2311.id && pkg2311.id==post2311.id &&')
    # No persistent digest index or misleading same_weights diagnostics.
    s=s[:s.index('    static void observe_package2311(')]+s[s.index('    static std::string root2313()'):]

    s=once(s,'if(ok)observe_package2311(pkg2311,h.checksum());','''
        if(ok && !full232){
            const bool portable=pkg2311.id && result232.marked && result232.trusted;
            const uint64_t generation=portable?pkg2311.id:identity232::local_generation();
            const uint64_t scope[]={uint64_t(portable),generation};
            h.update(scope,sizeof scope);
            ps5lm13::log("ordinary68 identity=direct_metadata full_digest=0 kv_cross_boot=%d",int(portable));
        }''')
    a='        identity22(&early2312);'
    s=once(s,'        llama_init = common_init_from_params(params_base);',
           '        const auto load68=ps5lm13::us();\n        llama_init = common_init_from_params(params_base);')
    s=once(s,a,'''        ps5lm13::log("fast68 load_setup_us=%llu", (unsigned long long)(ps5lm13::us()-load68));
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
