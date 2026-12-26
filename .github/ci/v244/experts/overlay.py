"""Overlay on the pinned model and cache after the #60 changes."""
from pathlib import Path
import re
from . import layout, iq4_layout

HERE = Path(__file__).resolve().parent


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"review expert overlay {old[:64]!r}, matches={s.count(old)}")
    return s.replace(old, new)


def constants(s):
    values = dict(SOURCE_SHA=layout.SOURCE_SHA, IQ2_BYTES=layout.SOURCE_BYTES,
                  IQ2_PAYLOAD=layout.PAYLOAD)
    values.update((key, value) for key, value in vars(iq4_layout).items() if key.isupper())
    return re.sub(r'@([A-Z0-9_]+)@', lambda m: str(values[m[1]]), s)


def header():
    s = (HERE / 'expert.hpp').read_text(encoding='utf8')
    arrays = ',\n'.join('    {'+','.join(f'{v}ULL' for v in group)+'}' for group in layout.OFFSETS)
    return constants(once(s,'@OFFSETS@',arrays))


def model_plan(s):
    # Resolve qwen4exp.* dimensions during the metadata-only package scan.
    a = 'm.arch = strs["general.architecture"];'
    return once(s, a, a + '''
    m.packed_main244=(m.arch=="ps5lm-swift-packed");
    if(m.packed_main244)m.arch="qwen4exp";''')


def loader(s):
    # Strictly scoped to the package-verified main file, never draft/PLE.
    a = 'metadata_ptr.reset(gguf_init_from_file(fname.c_str(), params));'
    # The FILE * constructor path repeats the same weights_map insertion.
    # Scope both edits to the named first shard, before split enumeration.
    boundary = 'auto paths = splits;'
    if s.count(a) != 1 or s.count(boundary) != 1:
        raise ValueError('review named GGUF loader and split enumeration')
    start = s.index(a)
    end = s.index(boundary, start)
    main = once(s[start:end], a, '''const bool packed244=expert244::is_main(fname);
        if(packed244){
            if(expert244::main244.logical.empty()||!params.no_alloc)
                throw std::runtime_error("Swift Packed requires verified streaming");
            const auto &h=expert244::main244.logical;
            metadata_ptr.reset(gguf_init_from_buffer(h.data(),h.size(),params));
        }else{
            '''+a+'''
        }''')
    a = 'weights_map.emplace(tensor_name, llama_tensor_weight(files.back().get(), 0, metadata, cur));'
    main = once(main,a,'''llama_tensor_weight w244(files.back().get(),0,metadata,cur);
            if(packed244){
                const auto &m=expert244::main244;
                if(files.back()->size()!=m.bytes)throw std::runtime_error("Swift Packed size changed");
                auto pos=m.regular.find(tensor_name);
                if(pos!=m.regular.end())w244.offs=pos->second;
                // Routed offsets remain logical until cache initialization.
            }
            weights_map.emplace(tensor_name,w244);''')
    return '#include "ps5lm-expert244.hpp"\n'+s[:start]+main+s[end:]


def package(s):
    anchor = 'inline Inventory inventory;'
    checks = '\n'.join((HERE/f).read_text(encoding='utf8') for f in ('iq4.inc','check.inc'))
    s = once(s, anchor, anchor + '\n' + constants(checks))
    s = once(s, 'if(full&&!inventory.full_scan){', '''if(full&&!inventory.full_scan){
        if(expert244::integrated){
            inventory.full_scan=true;
            if(!verify_main244(expert244::source_path,expert244::ple_path))return false;
        }''')
    return once(s, 'if(!trial.test)return true;', '''if(expert244::integrated){
        trial.id+=":swift-main-packed-v1:"+expert244::main244.source_hash;
        trial.test=true;
    }
    if(!trial.test)return true;''')


def app(s):
    anchor = 'ltrial::inventory.complete('
    s = once(s, anchor, '''if(initial18.model.packed_main244){
        if(!initial18.error.empty()||initial18.parts.size()!=2||
           !ltrial::verify_main244(initial18.parts[0],initial18.parts[1])){
            notify("PS5LM · Ошибка Swift Packed v1 или PLE. Проверьте обе части в models.");
            return 1;
        }
        ps5lm13::log("swift244 packed=v1 quant=%s bytes=%llu source_sha256=%s",
            expert244::main244.layout.iq4?"IQ4_XS":"IQ2_S",(unsigned long long)expert244::main244.bytes,
            expert244::main244.source_hash.c_str());
    }else if(initial18.model.arch=="qwen4exp" && initial18.model.n_embd==2048 &&
             initial18.model.pkg_tensors==912){
        notify("PS5LM · Замените первую часть Swift в models на Packed v1. Оставьте PLE.");
        return 1;
    }
    ''' + anchor)
    anchor = 'if(!menu2313 && local_screen && !ltrial::bind('
    return once(s, anchor, '''if(expert244::integrated && local_screen && !menu2313 && profile.active.at("--moe-stream")!="on"){
        notify("PS5LM · Для Swift Packed включите --moe-stream.");
        return 1;
    }
    ''' + anchor)


def profile(s):
    # Normalize only known old values. An unknown value still triggers recovery.
    a = 'static Map upgrade22(Map m) {'
    s = once(s, a, a + '''
    if(auto it=m.find("PS5LM_APR236");it!=m.end()){
        for(const auto *old244:{"expert","projection","pair","adaptive","early","gap16",
                                "dense","off","legacy","auto","budget1","budget2"})
            if(it->second==old244){it->second="packed";break;}
    }
    if(expert244::integrated && m.count("--moe-stream") && m.at("--moe-stream")=="off")
        m.at("--moe-stream")="on";''')
    return once(s, '{"build244","A"},', '''{"build244","A"},
                      {"expert244",{{"schema",2},{"verified",expert244::integrated},
                          {"menu_sha256","f228c4da63546fe17f41d43fd4bcf798dd81492d67d288780e3485ada8fbc8b0"},
                          {"source",expert244::status()}}},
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
    # Reject partial CPU placement before load_all_data can read a logical
    # expert offset as contiguous data. APR and read_at share file zero.
    anchor = 'prec_policy.load(ml, *this);'
    s = once(s, anchor, anchor + '''
    if(!ml.files.empty() && expert244::is_main(ml.files.front()->path())){
        if(!ml.stream_experts || ml.files.size()!=2 || ml.n_stream_experts<120 ||
           expert244::ple_path!=ml.files[1]->path())
            throw std::runtime_error("Swift Packed needs both shards and all experts streamed");
        unsigned found244=0;
        bool seen244[40][3]{};
        for(const auto &item:ml.stream_srcs){
            if(item.second.idx!=0)continue;
            for(unsigned il=0;il<40;++il)for(unsigned p=0;p<3;++p){
                if(item.second.offs!=expert244::main244.original[il][p])continue;
                if(seen244[il][p])throw std::runtime_error("Swift Packed duplicate stream");
                seen244[il][p]=true;
                ++found244;
            }
        }
        if(found244!=120)throw std::runtime_error("Swift Packed incomplete streamed expert set");
    }''')
    anchor = 'pimpl->apr->init(pimpl->files);'
    s = once(s, anchor, '''if(expert244::integrated && pimpl->files.size()==2 &&
           expert244::is_main(pimpl->files.front()->path())){
            if(pimpl->files.front()->size()!=expert244::main244.bytes)
                throw std::runtime_error("Swift Packed file changed");
            for(auto &layer244:expert244::mapped)layer244.store(0);
            expert244::apr_ready.store(false);
            expert244::attached.store(true);
        }
        ''' + anchor)
    anchor = 'active = true;\n        LLAMA_LOG_WARN("llama_model: PS5 APR active'
    s = once(s, anchor, '''active = true;
        if(expert244::integrated && expert244::attached.load() && file_ids.size()==2 &&
           file_ids[0]!=INVALID_ID && file_sizes[0]==expert244::main244.bytes)
            expert244::apr_ready.store(true);
        LLAMA_LOG_WARN("llama_model: PS5 APR active''')
    anchor = 'for (size_t i = 0; i < apr_items_tmp.size();) {'
    s = once(s, anchor, '''size_t used244=0;
        ''' + anchor)
    anchor = 'uint64_t       a_end = apr_items_tmp[i].a_end;'
    s = once(s, anchor, anchor + '''
            const bool packed244=expert244::integrated && f==0;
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
