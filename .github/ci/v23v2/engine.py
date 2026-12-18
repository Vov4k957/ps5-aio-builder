"""Generate a final independent patch against the exact post-0129 sources."""
import difflib,sys
from pathlib import Path
ci=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:])
updated={}
def edit(name,old,new):
    src=updated.get(name) or (root/name).read_text()
    if src.count(old)!=1:raise ValueError((name,old[:80],src.count(old)))
    updated[name]=src.replace(old,new)
def after(name,where,extra):edit(name,where,where+extra)
inc='ggml/include/'
srv='tools/server/'
ctx=srv+'server-context.cpp'
task=srv+'server-task.h'
model='src/llama-model.cpp'
meter=inc+'ps5lm-v23.h'
identity=srv+'ps5lm-identity232.hpp'
edit(inc+'ps5lm-v13.h','PS5V23.final run=','PS5V23.final-v2 run=')
# Drop the unreachable phase zero. Serialized phase numbers stay 1..4.
edit(meter,'Bin bins[5][5]','Bin bins[4][5]')
edit(meter,'request.bins[phase][bucket(n)]','request.bins[phase-1][bucket(n)]')
edit(meter,'request.bins[p][k]','request.bins[p-1][k]')
edit(meter,'Each M has','Each U2 has')
edit(meter,'ps5lm22::row("M\\t%d','ps5lm22::row("U2\\t%d')
# An observer must neither suppress a submit nor hide an already resident bank.
edit(model,'if(adapt_final || observe_final){','if(adapt_final){')
edit(model,'const bool control_final=clean_final &&','const bool control_final=adapt_final && clean_final &&')
edit(model,'if(metric.control())clean_final=false;','if(adapt_final && metric.control())clean_final=false;')
edit(model,'if(a.note(key_final,pf_wait_us+apr_sync_us-start_final))','''if(observe_final){
                if(++observed2[phase_final]%128==0)
                    ps5lm13::log("apr_observe2 phase=%d samples=%llu ready=%llu pending=%llu",
                        phase_final,observed2[phase_final],a.ready,a.pending);
            }else if(a.note(key_final,pf_wait_us+apr_sync_us-start_final))''')
after(model,'final23::Apr paired_final[5]{};','\n    unsigned long long observed2[5]{};')
# The composite fingerprint is still based on roles, paths, sizes and full
# digests. The separate on-disk metadata schema adds an independent change
# clock. It is never derived from the package name or file size.
edit(identity,'0x5053354841534802ull','0x5053354841534803ull')
edit(identity,'seconds,nanos,hash;','seconds,nanos,hash,changed=0,change_ns=0;')
edit(identity,'sizeof(Row)==9*sizeof(U)','sizeof(Row)==11*sizeof(U)')
edit(identity,'return !std::memcmp(&a,&b,8*sizeof(U));','return !std::memcmp(&a,&b,8*sizeof(U)) && a.changed==b.changed && a.change_ns==b.change_ns;')
after(identity,'inline U ns(...){return 0;}',r'''
template<class S> auto changeNs(const S&s,int)->decltype(U(s.st_ctim.tv_nsec)){return s.st_ctim.tv_nsec;}
template<class S> auto changeNs(const S&s,long)->decltype(U(s.st_ctimespec.tv_nsec)){return s.st_ctimespec.tv_nsec;}
inline U changeNs(...){return 0;}
template<class S> auto changeTime(const S&s,int)->decltype(U(s.st_ctime)){return s.st_ctime;}
template<class S> U changeTime(const S&,long){return 0;}
inline bool clock_ok(const Row&r){
    return r.changed && r.changed<UINT64_MAX/2 && r.change_ns>0 && r.change_ns<1000000000;
}''')
edit(identity,'ns(st,0),0};','ns(st,0),0,changeTime(st,0),changeNs(st,0)};')
edit(identity,'if(!reliable(r)){','if(!reliable(r) || !clock_ok(r)){')
edit(identity,'report(r,stage,issue(r),0);','report(r,stage,issue(r)?issue(r):"change_clock",0);')
edit(identity,'if(reliable(alt))r=alt;','''if(r.changed && alt.changed && (r.changed!=alt.changed || r.change_ns!=alt.change_ns))return fail("changed",0);
        if(reliable(alt) && clock_ok(alt))r=alt;''')
edit(identity,'issue(alt):"fd_ok"','issue(alt):clock_ok(alt)?"fd_ok":"change_clock_fd"')
edit(identity,'if(!reliable(now[i]))s.trusted=false;', 'if(!reliable(now[i]) || !clock_ok(now[i]))s.trusted=false;')
edit(identity,'if(!reliable(r)||!r.bytes','if(!reliable(r)||!clock_ok(r)||!r.bytes')
# Use bounded two-block streaming only for a fast request that cannot reuse
# any hashes. If creation of the second reader fails, restart sequentially.
edit(identity,'if(!stream<H>(parts[i],r,overlap)){','''bool read_ok=false;
        try{read_ok=stream<H>(parts[i],r,overlap || (!full && !s.trusted));}
        catch(const std::system_error&){read_ok=stream<H>(parts[i],r,false);}
        if(!read_ok){''')
edit(identity,'    H hash;\n    auto data=', '''    auto close2=[](FILE* file){std::fclose(file);};\n    std::unique_ptr<FILE,decltype(close2)> owner(f,close2);
    H hash;
    auto data=''')
edit(identity,'if(std::fclose(f)!=0)ok=false;\n    if(ok)r.hash','if(std::fclose(owner.release())!=0)ok=false;\n    if(ok)r.hash')
after(identity,'#include <condition_variable>','\n#include <system_error>')
edit(ctx,'ino=%llu size=%llu sec=%llu ns=%llu",','ino=%llu size=%llu sec=%llu ns=%llu csec=%llu cns=%llu",')
edit(ctx,'(unsigned long long)r.seconds,(unsigned long long)r.nanos);',
     '(unsigned long long)r.seconds,(unsigned long long)r.nanos,(unsigned long long)r.changed,(unsigned long long)r.change_ns);')
# Carry only the benchmark nonce and deadline, never text or chat credentials.
updated[inc+'ps5lm-bench2.h']=(ci/'bench.hpp').read_text()
after(task,'std::string view233_key;','\n    unsigned long long bench_nonce2=0,bench_until2=0;\n    bool bench_trace2=false;')
after(ctx,'#include "ps5lm-view233.hpp"','\n#include "ps5lm-bench2.h"')
after(ctx,'task.role17=ps5lm17::role(req.headers,trace_kind);','''
                if(task.params.stream && !task.tokens.has_mtmd && files.empty() && task.params.n_cmpl==1){
                    auto b=bench2::parse(req.headers,ps5lm13::us());
                    task.bench_nonce2=b.nonce;
                    if(task.params.sampling.reasoning_budget_tokens>=0 && task.params.sampling.reasoning_control)
                        task.bench_until2=b.deadline;
                    task.bench_trace2=b.trace && task.params.sampling.temp==0 && task.params.n_predict<=4096 &&
                        final23::mode("PS5LM_MEASURE_FINAL","sync");
                }''')
after(ctx,'ps5lm23::begin(slot.task->id,slots.size()==1);','''
            bench2::begin(slot.task->id,{slot.task->bench_nonce2,slot.task->bench_until2,slot.task->bench_trace2},slots.size()==1,slot.smpl.get());
            ''')
after(ctx,'ps5lm23::end(task->id,aborted13 || perf15.cancelled || ps5lm13::restart_needed());',"""
                    if(task->bench_nonce2)
                        ps5lm13::log("bench_end2 task=%d marker=%016llx output=%lld fresh=%lld cancelled=%d",
                            int(task->id),task->bench_nonce2,(long long)stats.n_gen,(long long)stats.n_prompt_processed,int(perf15.cancelled));
                    bench2::end(task->id);""")
after(ctx,'auto &r22=slot.output22;','''
        if(r22.in && !r22.closed && !r22.forced && r22.valid && slot.smpl &&
           slot.task->bench_until2 && slot.task->role17==ps5lm17::Role::chat &&
           bench2::due(slot.task->id,ps5lm13::us())){
            const bool applied=common_sampler_reasoning_budget_force(slot.smpl.get());
            if(applied)r22.forced=true;
            ps5lm13::log("budget2 task=%d applied=%d thought=%llu",slot.task->id,int(applied),r22.thought);
        }''')
sampling='common/sampling.cpp'
after(sampling,'#include "sampling.h"','\n#include "ps5lm-bench2.h"')
edit(sampling,'gsmpl->set_logits(ctx, idx);\n\n    // apply reasoning budget first',
     'gsmpl->set_logits(ctx, idx);\n    if(bench2::live.scope.trace && bench2::live.target==gsmpl)bench2::probe(cur_p,idx);\n\n    // apply reasoning budget first')
with out.open('w') as f:
    for name,new in updated.items():
        p=root/name
        old=p.read_text() if p.exists() else ''
        f.writelines(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'a/'+name if p.exists() else '/dev/null','b/'+name))
