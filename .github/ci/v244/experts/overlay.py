"""Overlay on the pinned model and cache after the #60 changes."""
from pathlib import Path
import re
from . import layout

HERE = Path(__file__).resolve().parent


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"review expert overlay {old[:64]!r}, matches={s.count(old)}")
    return s.replace(old, new)


def header():
    s = (HERE / 'expert.hpp').read_text(encoding='utf8')
    arrays = ',\n'.join('    {'+','.join(f'{v}ULL' for v in group)+'}' for group in layout.OFFSETS)
    return (s.replace('@HEADER@', ','.join(map(str, layout.header().rstrip(b'\0'))))
            .replace('@OFFSETS@', arrays).replace('@FILENAME@', layout.OUTPUT)
            .replace('@SOURCE_SHA@', layout.SOURCE_SHA))


def package(s):
    anchor = 'inline Inventory inventory;'
    s = once(s, anchor, anchor + '\n' + (HERE/'check.inc').read_text(encoding='utf8'))
    s = once(s, 'if(full&&!inventory.full_scan){', '''if(full&&!inventory.full_scan){
        if(expert244::enabled){
            inventory.full_scan=true;
            if(!verify_experts244(expert244::source_path,expert244::path))return false;
        }''')
    return once(s, 'if(!trial.test)return true;', '''if(expert244::enabled){
        trial.id+=":swift-expert-major-v1:"+std::string(expert244::source_hash);
        trial.test=true;
    }
    if(!trial.test)return true;''')


def app(s):
    # Include the sealed comparison receipt in the same index as module hashes.
    anchor = 'ltrial::inventory.complete('
    s = once(s, anchor, '''expert244::available=initial18.error.empty() && initial18.parts.size()==2 &&
        ltrial::verify_experts244(initial18.parts[0],sandbox_path("/app0/experts")+"/"+expert244::filename);
    ''' + anchor)
    anchor = 'if(!menu2313 && local_screen && !ltrial::bind('
    return once(s, anchor, '''const bool packed244=profile.active.count("PS5LM_APR236") && profile.active.at("PS5LM_APR236")=="packed";
    expert244::enabled=packed244 && local_screen && !menu2313 && expert244::available && profile.active.at("--moe-stream")=="on";
    if(packed244 && !expert244::enabled)
        notify("PS5LM · Expert GGUF unavailable or incompatible. Using original Swift.");
    ''' + anchor)


def profile(s):
    return once(s, '{"build244","A"},', '''{"build244","A"},
                      {"expert244",{{"schema",1},{"verified",expert244::available},
                          {"menu_sha256","7d48d057bf544039e242630db7aa3cf54a7bd494b868fe7c5aca7fd7ed4fd167"},
                          {"source",expert244::status(active.count("PS5LM_APR236") && active.at("PS5LM_APR236")=="packed")}}},
                      ''')


def moe(s):
    # Each logical request still owns exactly one destination, through DMA or
    # fallback. Cover synchronous, overlapped, staging and every prefetch hint.
    match = re.search(r'struct stream_src\s*\{\s*uint16_t\s+file;\s*uint64_t\s+offs;\s*\};', s)
    if not match:
        raise ValueError("review stream_src ABI")
    s = once(s, match[0], match[0][:-2]+'''    uint64_t step244=0;
        uint64_t at244(uint64_t e,uint64_t width)const{
            if(step244 && e>=256)throw std::runtime_error("invalid expert");
            return offs+e*(step244?step244:width);
        }
    };''')
    s = once(s, 'l.srcs.push_back(src);', '''expert244::map(unsigned(il),unsigned(l.srcs.size()),src,t);
                        l.srcs.push_back(src);''')
    pattern = (r'\b(ss?rc(?:13)?)\.offs\s*\+\s*(?:\(uint64_t\)\s*(e|f\.expert|top_e\[k\])'
               r'|uint64_t\((e|top_e\[k\])\))\s*\*\s*(esz|expert_size|bytes|len13)\b')
    s, count = re.subn(pattern, lambda m: f'{m[1]}.at244({m[2] or m[3]},{m[4]})', s)
    if count != 10 or re.search(r'\b(?:ss?rc\w*|\w*srcs\[\w+\])\.offs\s*\+', s):
        raise ValueError(f'review all expert addressing paths ({count})')
    s = once(s, 'if (!reqs.empty() && reqs.back().file == src.file && reqs.back().offs + reqs.back().size == offs)',
             'if (!src.step244 && !reqs.empty() && reqs.back().file == src.file && reqs.back().offs + reqs.back().size == offs)')
    return '#include "ps5lm-expert244.hpp"\n'+s


def model(s):
    # Registration precedes APR initialization so file_ids, file_sizes and
    # both the parallel and serial read_at fallbacks share the same index.
    anchor = 'pimpl->apr->init(pimpl->files);'
    s = once(s, anchor, '''if(expert244::enabled && pimpl->files.size()==expert244::file_id &&
           pimpl->files.front()->size()==expert244::source_bytes &&
           ps5_apr_engine::normalize_path(pimpl->files.front()->path())==
           ps5_apr_engine::normalize_path(expert244::source_path.c_str())){
            auto part=std::make_unique<llama_file>(expert244::path.c_str(),"rb",false);
            if(part->size()!=expert244::packed_bytes)
                throw std::runtime_error("Swift expert source changed");
            pimpl->files.emplace_back(std::move(part));
            for(auto &layer244:expert244::mapped)layer244.store(0);
            expert244::apr_ready.store(false);
            expert244::attached.store(true);
        }
        ''' + anchor)
    anchor = 'active = true;\n        LLAMA_LOG_WARN("llama_model: PS5 APR active'
    s = once(s, anchor, '''active = true;
        if(expert244::enabled && file_ids.size()==expert244::file_id+1 &&
           file_ids[expert244::file_id]!=INVALID_ID && file_sizes[expert244::file_id]==expert244::packed_bytes)
            expert244::apr_ready.store(true);
        LLAMA_LOG_WARN("llama_model: PS5 APR active''')
    anchor = 'for (size_t i = 0; i < apr_items_tmp.size();) {'
    s = once(s, anchor, '''size_t used244=0;
        ''' + anchor)
    anchor = 'uint64_t       a_end = apr_items_tmp[i].a_end;'
    s = once(s, anchor, anchor + '''
            const bool packed244=expert244::enabled && f==expert244::file_id;
            if(!packed244 || a_end-a_off>sync_bank_size-used244)used244=0;
            const size_t room244=sync_bank_size-used244;''')
    s = once(s, 'block236::join(a_off,a_end,apr_items_tmp[j].a_off,cand_end,extra,sync_bank_size)',
             'block236::join(a_off,a_end,apr_items_tmp[j].a_off,cand_end,packed244?0:extra,room244)')
    anchor = 'chunks_tmp.push_back({ f, a_off, a_end - a_off, 0, i, j });'
    s = once(s, anchor, anchor + '\n            if(packed244)used244+=a_end-a_off;')
    anchor = 'if (!rc13 && w.end>w.beg) {'
    s = once(s, anchor, anchor+'''
            if(b2310::work.obs.on && b2310::active()){
                const auto &first244=apr_items_tmp[chunks_tmp[w.beg].item_beg];
                auto &r244=b2310::work.obs.io244(ps5lm22::index(),first244.file,first244.size);
                ++r244.waves;
                for(size_t k=w.beg;k<w.end;++k){
                    const auto &c=chunks_tmp[k];
                    ++r244.ranges;
                    r244.bytes+=c.a_len;
                    r244.commands+=(c.a_len+MAX_SINGLE_READ-1)/MAX_SINGLE_READ;
                }
            }''')
    anchor = 'bk.owner236.take(block236::active,id);s236.sent+=used;'
    s = once(s, anchor, anchor+'''
            if(b2310::work.obs.on && b2310::active() && n){
                auto &r244=b2310::work.obs.io244(ps5lm22::index(),reqs[0].file,reqs[0].size);
                for(const auto &slot244:bk.slots){
                    r244.prefetch+=slot244.a_len;
                    r244.pf_commands+=(slot244.a_len+MAX_SINGLE_READ-1)/MAX_SINGLE_READ;
                }
            }''')
    # Attribute timing at the actual waits and copies. One submit group is
    # either routed projections, PLE or ordinary token rows for this Swift.
    for token, ref, op in (
        ('bool matched = false;\n            const bool control_final=', 'r', 'requests++'),
        ('fallback_reqs_tmp.push_back(r);', 'r', 'fallback++'),
        ('pf_hit_bytes += r.size;', 'r', 'hits++'),
        ('files[r.file]->read_at(r.offs, r.dst, r.size);\n            }\n        }\n        if (!copy_jobs_tmp.empty())', 'r', 'fallback++'),
        ('files[it.file]->read_at(it.offs, it.dst, it.size);', 'it', 'fallback++'),
        ('pf_wait_us += elapsed13;', 'reqs[pf_matches_tmp.front().req_idx]', 'pf_wait+=elapsed13'),
        ('total_wait_us += w_us;', 'apr_items_tmp[chunks_tmp[waves_tmp[wi].beg].item_beg]', 'wait+=w_us'),
    ):
        s = once(s, token, '''if(b2310::work.obs.on && b2310::active()){
                    const auto &item244='''+ref+''';
                    b2310::work.obs.io244(ps5lm22::index(),item244.file,item244.size).'''+op+''';
                }
                '''+token)
    for bytes_arg, ref in (('pf_copy_bytes','reqs[pf_matches_tmp.front().req_idx]'),
                           ('total_bytes','apr_items_tmp[chunks_tmp[w.beg].item_beg]')):
        anchor = 'copier.run(copy_jobs_tmp, '+bytes_arg+');'
        s = once(s, anchor, anchor+'''
            if(b2310::work.obs.on && b2310::active()){
                const auto &item244='''+ref+''';
                b2310::work.obs.io244(ps5lm22::index(),item244.file,item244.size).copy+=
                    std::max<int64_t>(0,ggml_time_us()-tc0);
            }''')
    return '#include "ps5lm-expert244.hpp"\n'+s


def phase(s):
    # A full hex block leaves no tail. fprintf("") is valid and returns zero,
    # which ps5lm22::row deliberately treats as a lost write.
    s = once(s, '\n        str[j]=0;ps5lm22::row("%s",str);',
             '\n        if(j){str[j]=0;ps5lm22::row("%s",str);}')
    # Keep a bounded early sample, then sparse windows in long requests.
    s = once(s, 'm.count>160 || ps5lm22::written>48*MiB',
             '(m.count>160 && (m.count>8192 || (m.count-1)%512>=40)) || ps5lm22::written>48*MiB')
    s = once(s, r'ps5lm22::row("R6\t%d\t%llu\t%llu\t%d\t%d\t%d\t%d\t%d",task,active,',
             r'''const bool packed244=sources[0].step244!=0;
    ps5lm22::row(packed244?"R6D\t%d\t%llu\t%llu\t%d\t%d\t%d\t%d\t%d":"R6\t%d\t%llu\t%llu\t%d\t%d\t%d\t%d\t%d",task,active,''')
    return once(s, 'for(size_t i=0;i<sources.size();++i)\n        ps5lm22::row("%c%u:%llu:%zu",',
                r'''for(size_t i=0;i<sources.size();++i)
        if(packed244)ps5lm22::row("%c%u:%llu:%zu:%llu",i?',':'\t',unsigned(sources[i].file),
            U(sources[i].offs),size_t(weights[i]->nb[2]),U(sources[i].step244));
        else ps5lm22::row("%c%u:%llu:%zu",''')
