"""Update the native app only after all v22 checks have passed."""
from pathlib import Path
import json,os,shutil,sys
from menu import import_menu

def edit(app):
    shutil.copyfile(Path(__file__).with_name('pool.hpp'),app/'pool23.hpp')
    def replace(path,old,new):
        p=app/path
        s=p.read_text()
        if s.count(old)!=1:raise ValueError((path,old))
        p.write_text(s.replace(old,new))
    main,ui='main.cpp','dashboard.cpp'
    for path in [main,ui]:
        replace(path,'#include "ps5lm-v22.h"','#include "ps5lm-v22.h"\n#include "pool23.hpp"')
    for tag in ['package:', 'draft candidates=']:
        replace(main,'V22 '+tag,'V23.1 '+tag)
    replace(main,'boot version=22 grid=','boot version=23.1 grid=')
    replace(main,'int64_t next_sample13=0, next_report13=0;', '''pool23::Peak peak23;
    int64_t next_sample13=0, next_report13=0;''')
    # Keep largest-at-2-MiB separate for v13 failure diagnostics.
    anchor='const bool busy13=task13>=0 || ps5lm::heap_requests_in_flight()>0;'
    replace(main,anchor,anchor+'''
            if(!fault13){
                static_assert(PS5_KERNEL_DIRECT_ALIGNMENT==pool23::unit,"direct memory unit changed");
                const auto start23=ps5lm13::us();
                const auto poolView23=pool23::sample(sceKernelGetDirectMemorySize(),
                    [](int64_t a,int64_t b,int64_t*at,size_t*len){
                        return sceKernelAvailableDirectMemorySize(a,b,PS5_KERNEL_DIRECT_ALIGNMENT,at,len);
                    });
                const auto &m23=ps5lm13::memory();
                const pool23::Layout live23{pool23::Bytes(bytes18),m23.sync_reserved.load(),m23.pf_reserved.load(),
                    m23.ckpt_read.load(),m23.ckpt_write.load(),m23.lattice.load(),m23.draft_output.load(),m23.draft_features.load()};
                const bool high23=peak23.observe(poolView23,live23);
                pool23::publish(poolView23);
                if(high23 || busy13!=active13 || (busy13 && now>=next_report13) ||
                   (!poolView23.complete && (peak23.incomplete & (peak23.incomplete-1))==0)){
                    ps5lm13::log("pool23 task=%d phase=%d complete=%d valid=%d rc=%d pool_B=%llu free_B=%llu largest_B=%llu ranges=%u probes=%u walk_us=%llu sampled_peak_B=%llu complete_count=%u partial_count=%u new_peak=%d",
                        task13,ps5lm22::index(),int(poolView23.complete),int(poolView23.valid),poolView23.error,
                        poolView23.total,poolView23.free,poolView23.largest,poolView23.ranges,poolView23.probes,
                        ps5lm13::us()-start23,peak23.used,peak23.accepted,peak23.incomplete,int(high23));
                    ps5lm13::log("layout23 task=%d new_peak=%d scratch_target_B=%llu sync_reserved_B=%llu pf_reserved_B=%llu read_B=%llu write_B=%llu lattice_B=%llu output_B=%llu features_B=%llu sync_overflow=%llu pf_skips=%llu",
                        task13,int(high23),live23.scratch,live23.sync,live23.prefetch,live23.read,live23.write,
                        live23.lattice,live23.output,live23.features,m23.sync_too_big.load(),m23.pf_cap_skips.load());
                }
            }else pool23::publish({});''')
    s=(app/main).read_text()
    at=s.index('                        auto f=ps5lm13::fragmentation(')
    end=s.index('                    }\n                    ps5lm13::log("mem task=',at)
    replace(main,s[at:end],'''                        const bool known=h13.has_in_use && h13.mapped>=h13.in_use;
                        ps5lm22::spare=known ? int((h13.mapped-h13.in_use)>>20) : -1;
''')
    s=(app/ui).read_text()
    at=s.index('        const int outside=ps5lm22::outside.load()')
    end=s.index('        const char *roles[]',at)
    replace(ui,s[at:end],'''        const auto mem23=pool23::read();
        put(l,f.regular,mem23.label(),kLeft,my,21,kInk);
        if(mem23.valid)meter(l,kLeft,my+16,400,mem23.fraction(),kInk.with_alpha(0.8f));
        const auto spare23=ps5lm22::spare.load();
        const std::string block23=mem23.valid ? std::to_string(mem23.largest/pool23::MiB)+" МБ" : "—";
        const std::string heap23=spare23>=0 ? std::to_string(spare23)+" МБ" : "—";
        put(l,f.regular,"Блок "+block23+"    Резерв кучи "+heap23,kLeft,my+47,16,kInk2);
''')
    replace(ui,'{ "Largest free block", gb(live_.free_gib) },','{ "Direct memory", pool23::read().label() },')
    import_menu('--header',app)
    p=app/'sce_sys/param.json'
    obj=json.loads(p.read_text())
    title=obj['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert obj['titleId']=='PPSA99575' and title['titleName']=='PS5LM V22'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.1'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    p.write_text(json.dumps(obj,indent=2)+'\n')

if __name__=='__main__':edit(Path(sys.argv[1]))
