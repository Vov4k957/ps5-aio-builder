"""Final, checked transformations for slot I/O and cache attribution."""
from lora.overlay import sub

def header(s):
    s=sub(s,'struct slot_action {','''struct slot_action {
        bool strict244 = false;''')
    return sub(s,'struct server_task_result_slot_save_load : server_task_result {',
               '''struct server_task_result_slot_save_load : server_task_result {
    json image244;''')

def slot_metadata(s):
    # Read-only comparison for a receipt already held by Link. Do not return
    # filenames, contents, directory entries or the size of an unknown image.
    a='        if (action == "save") {\n            return handle_slots_save(req, id_slot);'
    s=sub(s,a,"""        if (action == "verify244") {
            const auto matches244 = [&]() -> bool {
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
                if (id_slot != 0 || id_slot_str != "0" || !ltrial::trial.test ||
                    ltrial::trial.root.empty() || !params.slot_park_path.empty() ||
                    params.slot_save_path != ltrial::trial.root + "/slots/" || req.body.size() > 256)
                    return false;
                std::string name;
                int64_t expected = 0;
                try {
                    const auto body = json::parse(req.body);
                    if (!body.is_object() || body.size()!=2 || !body.contains("filename") ||
                        !body.at("filename").is_string() || !body.contains("bytes") ||
                        !body.at("bytes").is_number_integer())return false;
                    name = body.at("filename").get<std::string>();
                    expected = body.at("bytes").get<int64_t>();
                } catch (const std::exception &) {
                    return false;
                }
                if (name.size()!=41 || name.compare(0,5,"a244-")!=0 || name.substr(37)!=".bin" ||
                    name.find_first_not_of("0123456789abcdef",5)!=37 || expected<=0)return false;
                const auto dir = ltrial::trial.root + "/slots";
                const auto path = dir + "/" + name;
                const int d = ::open(dir.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
                if (d<0)return false;
                struct stat owner{},file{},named{};
                const bool controlled = ::fstat(d,&owner)==0 && S_ISDIR(owner.st_mode) &&
                    ((owner.st_mode&07777)==0700 || (owner.st_mode&07777)==0755);
                if (::close(d)!=0 || !controlled || ::stat(path.c_str(),&named)!=0 ||
                    !S_ISREG(named.st_mode) || named.st_uid!=owner.st_uid ||
                    (named.st_mode&07777)!=0600 || named.st_nlink>1)return false;
                const int f = ::open(path.c_str(),O_RDONLY|O_NOFOLLOW);
                if (f<0)return false;
                // Metadata only. No reading payloads, chmod, rename or removal.
                const bool match = ::fstat(f,&file)==0 && S_ISREG(file.st_mode) &&
                    file.st_uid==owner.st_uid && (file.st_mode&07777)==0600 &&
                    file.st_dev==named.st_dev && file.st_ino==named.st_ino &&
                    file.st_nlink<=1 && file.st_size>0 && file.st_size==named.st_size &&
                    static_cast<int64_t>(file.st_size)==expected;
                return ::close(f)==0 && match;
#else
                return false;
#endif
            };
            res->ok(json{{"verified244",matches244()}});
            return res;
        }
"""+a)
    return '#include <sys/stat.h>\n#include <fcntl.h>\n#include <unistd.h>\n'+s


def images(s):
    # Keep the on-disk format. Count only materialized entries, not the source list.
    a='bool save_slot_checkpoints(const std::string & filepath, const server_slot & slot, size_t & n_written)'
    s=sub(s,a,a[:-1]+', size_t & written244)')
    a='ofs.seekp(count_at);'
    s=sub(s,a,'written244 = count;\n        '+a)
    a='size_t load_slot_checkpoints(const std::string & filepath, size_t offset, server_slot & slot)'
    s=sub(s,a,a[:-1]+', size_t & declared244, size_t & file244)')
    i=s.index('size_t load_slot_checkpoints(')
    j=s.index('bool save_slot_draft(',i)
    section=sub(s[i:j],'const size_t file_size = ifs ?', 'const size_t file_size = file244 = ifs ?')
    a='std::list<std::shared_ptr<common_prompt_checkpoint>> checkpoints;'
    section=sub(section,a,'declared244 = count;\n        '+a)
    s=s[:i]+section+s[j:]
    a='size_t nwrite_ckpt = 0;'
    s=sub(s,a,'''const size_t expected244 = slot->prompt.checkpoints.size();
                    size_t actual244 = 0;
                    '''+a)
    s=sub(s,'save_slot_checkpoints(staged11.temp, *slot, nwrite_ckpt)',
          'save_slot_checkpoints(staged11.temp, *slot, nwrite_ckpt, actual244)')
    a='if (!staged11.publish()) {'
    s=sub(s,a,'''const bool complete244 = actual244 == expected244 && (!ctx_dft || nwrite_dft > 0);
                    // The two existing switch clients reserve these names. Fail closed
                    // even when they predate the explicit strict244 request flag.
                    const bool managed244 = ps5lm_ssd::managed_name244(filename);
                    if ((task.slot_action.strict244 || managed244) && !complete244) {
                        ps5lm13::log("slot244 op=reject expected=%zu points=%zu draft_B=%zu",
                            expected244, actual244, size_t(nwrite_dft));
                        send_error(task,"Incomplete slot image, previous save preserved",ERROR_TYPE_SERVER);
                        break;
                    }
                    '''+a)
    a='const size_t nread_ckpt = load_slot_checkpoints(filepath, nread, *slot);'
    s=sub(s,a,'''size_t expected244 = 0, file244 = 0;
                    const size_t nread_ckpt = load_slot_checkpoints(filepath, nread, *slot, expected244, file244);''')
    # Do not infer whether a legacy writer omitted points. Restore reports
    # the file's declared count and how many survived import and verification.
    a='const double t_restore_ms = (t_end - t_start) / 1000.0;'
    s=sub(s,a,a+'''
                    const size_t actual244 = slot->prompt.checkpoints.size();
                    const bool complete244 = actual244 == expected244 && (!expected244 || nread_ckpt) &&
                        (!ctx_dft || nread_dft > 0) && file244 == nread + nread_ckpt + nread_dft;''')
    for op,stem in [('save','nwrite'),('restore','nread')]:
        a='res->n_bytes  = '+stem+' + '+stem+'_ckpt + '+stem+'_dft;'
        s=sub(s,a,a+'''
                    const size_t skipped244 = expected244>actual244 ? expected244-actual244 : 0;
                    res->image244 = json{
                        {"requested", expected244}, {"points", actual244}, {"skipped", skipped244},
                        {"target_B", STEM}, {"checkpoints_B", STEM_ckpt}, {"draft_B", STEM_dft},
                        {"complete", complete244}};
                    // A target-only image has no draft append log. Bind its receipt
                    // to the managed filename without logging arbitrary client paths.
                    if (complete244 && !ctx_dft && ps5lm_ssd::managed_name244(filename))
                        ps5lm13::log("slot_file244 op=OP name=%s bytes=%zu",filename.c_str(),size_t(res->n_bytes));
                    ps5lm13::log("slot244 op=OP tokens=%zu bytes=%zu points=%zu draft_B=%zu requested=%zu skipped=%zu complete=%d",
                        size_t(slot->prompt.tokens.size()),size_t(res->n_bytes),actual244,size_t(STEM_dft),
                        expected244, skipped244, int(complete244));'''.replace('STEM',stem).replace('OP',op))
        i=s.index('server_routes::handle_slots_'+op+'(')
        j=s.index('res->ok(result->to_json());',i)
        if op=='save':
            a='task.slot_action.filepath = filepath;'
            interval=sub(s[i:j],a,a+'''
        if (request_data.contains("strict244")) {
            if (!request_data.at("strict244").is_boolean()) {
                res->error(format_error_response("Invalid strict244 flag", ERROR_TYPE_INVALID_REQUEST));
                return res;
            }
            task.slot_action.strict244 = request_data.at("strict244").get<bool>();
        }''')
            s=s[:i]+interval+s[j:]
            j=i+len(interval)
        s=s[:j]+'''auto response244 = result->to_json();
    if (auto *image = dynamic_cast<server_task_result_slot_save_load *>(result.get()))
        response244["image244"] = image->image244;
    res->ok(response244);'''+s[j+len('res->ok(result->to_json());'):]
    return s

def writer(s):
    # App and linked server use the same inline signal. Sample whole operations
    # only. There is no per-block synchronization or synthetic probe.
    s='#include "../../third_party/llama.cpp/ggml/include/ps5lm-idle244.h"\n'+s
    a='if (!ch.ftp.end(error)) {'
    s=sub(s,a,a+'''
                idle244::signal().fail(error,ps5lm::ftp_disk_full(error),true);''')
    a='ch.finish_call_locked(/*keep_xfer=*/false, /*ftp_alive=*/true);'
    s=sub(s,a,a+'''
                ++idle244::signal().commits;''')
    a='ps5lm::log_line("prompt-cache[ch%d]: could not begin'
    s=sub(s,a,'idle244::signal().fail(error,ps5lm::ftp_disk_full(error),false);\n        '+a)
    a='ch.bytes += size;'
    i=s.index(a)
    j=s.index('ch.ftp.close();',i)
    return s[:j]+'idle244::signal().fail(error,ps5lm::ftp_disk_full(error),false);\n            '+s[j:]

def idle(s):
    s='#include "ps5lm-idle244.h"\n'+s
    s=sub(s,'uint64_t slot_change244 = 0;', '''idle244::Backoff idle_backoff244;
    uint64_t slot_change244 = 0;''')
    a='if (slot.t_presave_retry_after > 0 && now_us < slot.t_presave_retry_after) {'
    s=sub(s,a,'''if (!slot.idle_backoff244.eligible(slot.t_last_used)) continue;
            '''+a)
    a='saved = slot.prompt_presave(*prompt_cache, should_abort, urgent_time_us, &aborted, spec.get());'
    s=sub(s,a,'slot.idle_backoff244.begin();\n                '+a)
    a='ps5lm13::log("idle_saved slot='
    s=sub(s,a,'''if (slot.idle_backoff244.count) ps5lm13::log("idle_recovered slot=%d",slot.id);
                slot.idle_backoff244={};
                '''+a)
    i=s.index('ps5lm13::log("idle_failed slot=')
    j=s.index('min_rem_ms = (min_rem_ms < 0) ? backoff_ms',i)
    return s[:i]+'''const bool blocked244=slot.blocked_turn18==slot.t_last_used;
                auto &retry244=slot.idle_backoff244;
                const int64_t backoff_ms=blocked244 ? 0 : retry244.failure(slot.t_last_used);
                if (blocked244 || retry244.count==1 || !backoff_ms)
                    ps5lm13::log("idle_failed slot=%d route=%d permanent=%d reason=%s retry_ms=%lld",
                        slot.id,int(prompt_cache->park18),int(!backoff_ms),
                        blocked244 ? "profile" : idle244::name(retry244.reason),(long long)backoff_ms);
                if (!backoff_ms) {
                    slot.t_presave_retry_after=-1;
                    continue;
                }
                slot.t_presave_retry_after=ggml_time_us()+1000*backoff_ms;
                '''+s[j:]

def scheduler_header(s):
    return sub(s,'int selected20=-1;', '''int selected20=-1;
    bool snapshot244=false;''')

def scheduler(s):
    # selected20 deliberately omits exact matches. Also capture exact hits.
    a='selected20 = it_best != states.end()'
    return sub(s,a,'snapshot244 = it_best != states.end();\n        '+a)

def provenance(s):
    # Persist the last *applied* source through rewind/fallback until the first
    # token. A successful file read alone says nothing about prefix reuse.
    a='uint64_t slot_change244 = 0;'
    s=sub(s,a,a+'''
    int lookup244 = -1;
    const char *source244 = "live";
    const char *miss244 = "no_match";
    int origin244 = -1;
    int64_t boundary244 = 0;
    void point244(const common_prompt_checkpoint &point) {
        source244 = point.ssd11 ? "checkpoint" : "memory_point";
        origin244 = point.ssd11 ? point.ssd11->task13 : point.id_task;
        boundary244 = point.n_tokens;
    }''')
    a='prompt_cache->selected20=-1;'
    s=sub(s,a,a+'\n        prompt_cache->snapshot244=false;')
    a='if (ok) ps5lm20::trace(task,"snapshot",prompt_cache->selected20);'
    s=sub(s,a,a+'''
        slot.lookup244 = ok && prompt_cache->snapshot244 ? task.id : -1;''')
    a='slot.aborted13=slot.checked13=false;'
    s=sub(s,a,a+'''
        slot.source244="live";
        slot.miss244="no_match";
        slot.origin244=-1;
        slot.boundary244=0;''')
    a='slot.prompt.checkpoints.remove(reuse.ckpt);'
    s=sub(s,a,'slot.miss244="point_failed";\n                                    '+a)
    a='reuse.n_past   = rewound_n_past;'
    s=sub(s,a,a+'''
                                        slot.source244="disk_rewind";
                                        slot.boundary244=rewound_n_past;''')
    a='pos_next = reuse.pos_next;'
    s=sub(s,a,'''if (read11 && reuse.ckpt && reuse.n_past>0)
                                    slot.point244(*reuse.ckpt);
                                '''+a)
    a='if (sys_ok) {\n                                            slot.prompt.tokens'
    s=sub(s,a,'''if (!sys_ok) slot.miss244="system_failed";
                                        if (sys_ok) {
                                            slot.source244="system";
                                            slot.origin244=-1;
                                            slot.boundary244=int64_t(e->tokens.size());
                                            slot.prompt.tokens''')
    a='slot.stats.n_prompt_cached = n;'
    s=sub(s,a,a+'''
                                    slot.point244(meta11);''')
    a='slot.perf15.generated(slot.task->id);'
    s=sub(s,a,a+'''
                const auto reused244=slot.stats.n_prompt_cached;
                const char *src244 = !reused244 ? "recompute" :
                    (!slot.boundary244 && slot.lookup244==slot.task->id ? "snapshot" : slot.source244);
                ps5lm13::log("cache244 task=%d src=%s used=%lld boundary=%lld source_task=%d reason=%s warm=%s candidate=%llu",
                    slot.task->id,src244,(long long)reused244,(long long)slot.boundary244,slot.origin244,
                    reused244 ? "hit" : !slot.task->params.cache_prompt ? "disabled" : slot.miss244,
                    ltrial::prefix_hint.warm_status.load(),
                    (unsigned long long)ltrial::prefix_hint.warm_tokens.load());''')
    # Reuse the existing capture trace; no additional wait or disk I/O.
    a='ps5lm13::log("capture task=%d n=%lld us=%llu",id_task,(long long)cur.n_tokens,ps5lm13::us()-capture13);'
    return sub(s,a,'''ps5lm13::log("capture task=%d n=%lld us=%llu role=%s optional=%d",id_task,
            (long long)cur.n_tokens,ps5lm13::us()-capture13,role16,
            int(optional15 && !pinned && !sys_boundary && !prompt_pin14));''')

def server(s):
    return slot_metadata(provenance(idle(images(s))))
