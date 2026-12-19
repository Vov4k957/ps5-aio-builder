"""Generate the overlay against the pinned tree after all earlier patch tests."""
import difflib
from pathlib import Path
import sys

def generate(llama):
    patch=[]
    def change(path,*changes):
        old=new=(llama/path).read_text()
        for before,after in changes:
            if new.count(before)!=1:
                raise ValueError(f'{path} {before!r} count={new.count(before)}')
            new=new.replace(before,after)
        patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'a/'+path,'b/'+path))
    def after(a,b):return a,a+'\n'+b
    def before(a,b):return a,b+'\n                '+a
    change('ggml/include/ps5lm-v13.h',('PS5V23.16 run=','PS5V24.3 run='))
    change('ggml/include/ps5lm-block2.h',
        ('struct Work {',Path(__file__).with_name('metrics.inc').read_text()+'\nstruct Work {\n    Verify24 v24;'),
        ('repeated[4]{},routes[4]{}','repeated[8]{},routes[8]{}'),
        ('n>4 || size!=size_t(k*n)','n>8 || size!=size_t(k*n)'),
        ('unsigned long long used[4]{};', 'unsigned long long used[4]{},prev24[4]{},all24[4]{};'),
        after('used[id>>6]|=bit;', '            if(prev24[id>>6]&bit)++work.v24.adjacent[n-1];'),
        ('    }\n}\ninline void finish(int task,bool valid){','''        for(int word=0;word<4;++word){
            prev24[word]=row[word];
            all24[word]=i?(all24[word]&row[word]):row[word];
        }
    }
    for(auto bits:all24)work.v24.common[n-1]+=__builtin_popcountll(bits);
    ++work.v24.matched[n-1];
}
inline void finish(int task,bool valid){'''),
        after('const auto &w=work; const auto &d=w.draft;', '''    w.v24.report(task);
    for(int i=1;i<8;i++)if(w.routes[i])
        log("route24 task=%d rows=%d groups=%llu routes=%llu repeated=%llu adjacent=%llu common=%llu invalid=%llu",
            task,i+1,w.v24.matched[i],w.routes[i],w.repeated[i],w.v24.adjacent[i],w.v24.common[i],w.out_of_range);'''))
    change('ggml/src/ggml-vulkan/ggml-vulkan.cpp',
        after('w.stateB+=uint64_t(S_v)*S_v*H*n_seqs*writes*sizeof(float);',
            '        w.v24.state(n_tokens,writes,uint64_t(S_v)*S_v*H*n_seqs*sizeof(float));'))
    def clock(a,name):
        return a,('{\n                    const auto t24=b2310::active()?b2310::us():0;\n                    '+a+
            '\n                    if(t24)b2310::work.v24.'+name+'+=b2310::us()-t24;\n                }')
    change('tools/server/server-context.cpp',
        ('const uint32_t n_rollback = slot.spec_draft.size() + 1 - accepted.size();',
         '''const b2310::Boundary24 boundary24(slot.spec_draft.size(),accepted.size());
                const uint32_t n_rollback = uint32_t(boundary24.rejected);'''),
        ('slot.diag13.verify(n_draft,accepted.size()-1);','slot.diag13.verify(n_draft,boundary24.kept);'),
        ('common_speculative_accept(spec.get(), slot.id, accepted.size() - 1);',
         'common_speculative_accept(spec.get(), slot.id, boundary24.kept);'),
        clock('common_speculative_draft(spec.get());','draft'),
        clock('ok = common_speculative_process(spec.get(), batch.view);','process'),
        ('else if (verifying13) window13.verify_time+=dt13;', '''else if (verifying13) {
                    window13.verify_time+=dt13;
                    if(b2310::active())b2310::work.v24.verify_clock+=dt13;
                }'''),
        after('m.reject+=n_rollback;', '                        b2310::work.v24.accept(n_draft,accepted.size(),n_rollback,b2310::work.v24.verify_clock,b2310::work.stateB);'))
    call='const int32_t rc = llama_process(ctx_dft, LLAMA_PROCESS_TYPE_DECODE, batch_inject.get());'
    change('common/speculative.cpp',
        before('if (use_dev_features) {\n                    // the features are the target batch rows',
               'const auto gather24=b2310::active()?b2310::us():0;'),
        after('                    '+call,'                    if(gather24)b2310::work.v24.inject(true,n_chunk,b2310::us()-gather24,rc==0);'),
        after('\n                '+call,'                if(gather24)b2310::work.v24.inject(false,n_chunk,b2310::us()-gather24,rc==0);'))
    return ''.join(patch)

if __name__=='__main__':
    Path(sys.argv[2]).write_text(generate(Path(sys.argv[1])))
