"""Stream complete managed slot images through the private checkpoint writer."""
from pathlib import Path
from lora.overlay import sub

def ssd(s):
    text=Path(__file__).with_name('slot-stream244.inc').read_text()
    a='struct File16 {'
    return '#include <cstring>\n#include <fstream>\n#include <new>\n'+sub(s,a,text+'\n'+a)

def server(s):
    # Run after reliability.images. Both managed names are strict, even
    # for older Link clients. No generic API file can opt into this path.
    i=s.index('                    // The two existing switch clients')
    j=s.index('                    if ((task.slot_action.strict244 || managed244)',i)
    managed=s[i:j]
    s=s[:i]+s[j:]
    a='                    const ps5lm_ssd::SlotWrite staged11(filepath);'
    s=sub(s,a,managed+a+'''
                    ps5lm_ssd::SlotStream244 image_io244;
                    ps5lm_ssd::SlotStream244 *fast244=nullptr;
                    if(ltrial::trial.persistent_agent && managed244 && !ltrial::trial.root.empty() &&
                       filepath==ltrial::trial.root+"/slots/"+filename &&
                       filepath.compare(0,sizeof("/data/PS5LM/cache/profiles/saved/")-1,
                                        "/data/PS5LM/cache/profiles/saved/")==0){
                        // A slow pending checkpoint must not hold a PS5W transaction open.
                        if(disk_points11())prompt_cache->writer11.finish();
                        staged11.remove244=false;
                        const int port244=image_io244.begin(staged11.temp);
                        if(port244==0){
                            send_error(task,"Cannot start private slot stream",ERROR_TYPE_SERVER);
                            break;
                        }
                        if(port244>0)fast244=&image_io244;
                        ps5lm13::log("slot_stream244 port=%d",port244);
                    }''')
    s=sub(s,'if(ltrial::trial.test && !staged11.reserve244())',
          'if(ltrial::trial.test && !fast244 && !staged11.reserve244())')
    a='const size_t nwrite = llama_state_seq_save_file('
    s=sub(s,a,'''const size_t nwrite = fast244 ? llama_state_seq_save_stream(
                        ctx_tgt,slot->id,reinterpret_cast<const llama_token *>(packed.data()),
                        packed.size()/sizeof(llama_token),ps5lm_ssd::SlotStream244::sequence,fast244)
                        : llama_state_seq_save_file(''')
    i=s.index('const size_t nwrite = fast244')
    j=s.index('if (!staged11.publish())',i)
    part=sub(s[i:j],'if (nwrite == 0)', 'if (!nwrite || (fast244 && (!fast244->ok || nwrite!=fast244->bytes)))')
    part=sub(part,'save_slot_checkpoints(staged11.temp, *slot, nwrite_ckpt, actual244)',
             'save_slot_checkpoints(staged11.temp, *slot, nwrite_ckpt, actual244, fast244)')
    part=sub(part,'save_slot_draft(staged11.temp, *slot, nwrite_dft)',
             'save_slot_draft(staged11.temp, *slot, nwrite_dft, fast244)')
    s=s[:i]+part+'''if(fast244){
                        if(!fast244->commit(nwrite,nwrite_ckpt,nwrite_dft)){
                            send_error(task,"Slot stream incomplete, previous save preserved",ERROR_TYPE_SERVER);
                            break;
                        }
                        // Only a successful end owns the new private .part.
                        staged11.remove244=true;
                    }
                    '''+s[j:]
    for name in ('ckpt_write','ckpt_write_buf'):
        a='static void '+name+'(std::ofstream & ofs,'
        s=sub(s,a,a.replace('std::ofstream','ps5lm_ssd::Appendix244'))
    for name,flags in [('checkpoints','std::ios::binary | std::ios::in | std::ios::ate'),
                       ('draft','std::ios::binary | std::ios::app')]:
        i=s.index('bool save_slot_'+name+'(')
        j=s.index(') const {',i)
        s=s[:j]+', ps5lm_ssd::SlotStream244 *fast244'+s[j:]
        s=sub(s,'std::ofstream ofs(filepath, '+flags+');',
                'ps5lm_ssd::Appendix244 ofs(filepath, '+flags+', fast244);')
    a='''const auto count_at=ofs.tellp();
        ckpt_write(ofs, &count,   sizeof(count),   n_written);'''
    s=sub(s,a,'''const auto count_at=fast244 ? std::streampos(0) : ofs.local.tellp();
        if(slot.prompt.checkpoints.size()>UINT32_MAX)return false;
        const uint32_t declared244=fast244 ? uint32_t(slot.prompt.checkpoints.size()) : 0;
        ckpt_write(ofs, &declared244, sizeof(declared244), n_written);''')
    a='''ofs.seekp(count_at);
        ofs.write(reinterpret_cast<const char *>(&count),sizeof(count));'''
    s=sub(s,a,'''if(fast244){
            if(count!=declared244)return false;
        }else{
            ofs.local.seekp(count_at);
            ofs.write(reinterpret_cast<const char *>(&count),sizeof(count));
        }''')
    a='auto materialized11=open_point11(ckpt,-1,scratch);'
    return sub(s,a,'if(!ofs)return false;\n            '+a)

def restore(s):
    # Keep only live ticket references through prompt.clear(), never load
    # another slot or scan the disk. A switched profile starts with no hits.
    a='size_t load_slot_checkpoints('
    i=s.index(a)
    j=s.index(') const {',i)
    s=s[:i]+'using Previous244=std::array<ref11,16>;\n    '+s[i:j]+', Previous244 &previous244'+s[j:]
    i=s.index('case SERVER_TASK_TYPE_SLOT_RESTORE:')
    j=s.index('case SERVER_TASK_TYPE_SLOT_ERASE:',i)
    part=sub(s[i:j],'size_t nread = 0;', 'Previous244 previous244{};\n                    size_t nread = 0;')
    a='''if (prompt_cache) {
                            prompt_cache->release_slot_lineage(slot->id, true);'''
    part=sub(part,a,'''if(ltrial::trial.persistent_agent && paired12() && disk_points11() &&
                           params_base.n_parallel==1 && !restored.has_media() && !slot->prompt.tokens.has_media() &&
                           restored.size()>0 && restored.size()==slot->prompt.tokens.size() &&
                           slot->prompt.tokens.get_common_prefix(restored)==restored.size()){
                            size_t next244=0;
                            for(const auto &p:slot->prompt.checkpoints){
                                if(next244>=previous244.size())break;
                                if(p && p->ssd11 && p->ssd11->state.load(std::memory_order_acquire)==1 &&
                                   p->ssd11->meter==prompt_cache->writer11.meter)
                                    previous244[next244++]=p;
                            }
                        }
                        '''+a)
    a='load_slot_checkpoints(filepath, nread, *slot, expected244, file244);'
    part=sub(part,a,a[:-2]+', previous244);\n                    previous244={};')
    s=s[:i]+part+s[j:]
    a='if (disk_points11() && !prompt_cache->queue_checkpoint11(cur,ps5lm17::auxiliary(slot.view17.owner))) {'
    return '#include <array>\n'+sub(s,a,'''if(disk_points11() && paired12()){
                for(auto &prior:previous244){
                    if(!prior || prior->n_tokens!=cur.n_tokens ||
                       prior->pos_min!=cur.pos_min || prior->pos_max!=cur.pos_max)continue;
                    auto t=prior->ssd11;
                    prior.reset();
                    if(!t || !ps5lm_ssd::identical244(*t,cur))continue;
                    // Keep the imported metadata (in particular id_task=-1).
                    // Share the existing ticket's lifetime and disk accounting.
                    cur.ssd11=t;
                    decltype(cur.data_tgt){}.swap(cur.data_tgt);
                    decltype(cur.data_dft){}.swap(cur.data_dft);
                    decltype(cur.data_spec){}.swap(cur.data_spec);
                    ps5lm13::log("slot_reuse244 n=%lld verified_B=%zu",(long long)cur.n_tokens,t->bytes());
                    break;
                }
            }
            if (disk_points11() && !cur.ssd11 && !prompt_cache->queue_checkpoint11(cur,ps5lm17::auxiliary(slot.view17.owner))) {''')

def timing(s):
    # A slot operation spans more than file I/O. Keep durations disjoint.
    for op,marks in [
        ('save',('const size_t nwrite = fast244','const size_t expected244 = slot->prompt.checkpoints.size();',
                 'size_t nwrite_dft = 0;','const bool complete244 = actual244 == expected244 && (!ctx_dft')),
        ('restore',('Previous244 previous244{};','const size_t nread_ckpt = load_slot_checkpoints(',
                    'const size_t nread_dft  = load_slot_draft(','if (paired12() && !nread_dft) {'))]:
        for i,a in enumerate(marks):
            s=sub(s,a,'const auto io_stamp244_'+str(i)+'=ggml_time_us();\n                    '+a)
        a='const double t_'+op+'_ms = (t_end - t_start) / 1000.0;'
        s=sub(s,a,a+'''
                    ps5lm13::log("slot_io244 op=OP prep_us=%lld target_us=%lld points_us=%lld draft_us=%lld finish_us=%lld",
                        (long long)(io_stamp244_0-t_start),(long long)(io_stamp244_1-io_stamp244_0),
                        (long long)(io_stamp244_2-io_stamp244_1),(long long)(io_stamp244_3-io_stamp244_2),
                        (long long)(t_end-io_stamp244_3));'''.replace('OP',op))
    return s
