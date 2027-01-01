"""Apply A after #49 in a disposable runner with the direct Link settings interface."""
from pathlib import Path
import difflib,json,os,re,sys
import engine,paired,reliability,streaming,latency
from dspine import overlay as ds
from lora import overlay as lt
from experts import overlay as ex
from experts import timing,overlap
import ple
from profile import profile,main,page,modules,dashboard
here=Path(__file__).resolve().parent
options={'PS5LM_CACHE236':'lrfu','PS5LM_ROWS236':'mask keep keep-mask','PS5LM_PAIR_FINAL':'guard244 index244'}

def engine_patch(root):
    ll=root/'third_party/llama.cpp'
    if 'PS5V24.3 run=' not in (ll/'ggml/include/ps5lm-v13.h').read_text():
        raise ValueError('expected pinned post-0138 protocol')
    transforms={
        'src/llama-model-loader.cpp':[ex.loader],
        'src/llama-model.h':[ple.model_h],
        'src/models/models.h':[ple.models_h],
        'src/models/qwen4exp.cpp':[lt.graph,ds.graph,ple.graph],
        'src/llama-graph.cpp':[lt.experts,engine.graph,ds.reset,overlap.graph],
        'src/llama-moe-cache.cpp':[engine.moe,ex.moe,timing.moe,overlap.moe],
        'ggml/src/ggml-vulkan/ggml-vulkan.cpp':[engine.vulkan,timing.vulkan],
        'src/llama-model.cpp':[engine.model,ex.model,timing.model],
        'src/llama-context.cpp':[lt.capture,engine.context,ds.context],
        'src/llama-context.h':[ds.context_h],
        'src/llama-kv-cache.h':[ds.kv],
        'src/llama-graph.h':[ds.result],
        'include/llama.h':[ds.api],
        'common/speculative.cpp':[ds.spec],
        'ggml/include/ps5lm-block2.h':[engine.block],
        'ggml/include/ps5lm-block236.h':[engine.phase,ex.phase],
        'tools/server/ps5lm-identity232.hpp':[lt.identity],
        'tools/server/server-context.cpp':[lt.server,paired.server,engine.server,engine.slot,ds.server,reliability.server,streaming.server,streaming.restore,streaming.timing,latency.server],
        'tools/server/server-task.h':[reliability.header],
        'tools/server/ps5lm-view233.hpp':[lt.view],
        'tools/server/ps5lm-ssd.hpp':[paired.ssd,streaming.ssd,latency.ssd],
        'tools/server/server-slot-sched.cpp':[paired.scheduler,reliability.scheduler],
        'tools/server/server-slot-sched.h':[reliability.scheduler_header],
    }
    shaders='ggml/src/ggml-vulkan/vulkan-shaders/'
    for kind in ('iq2_s','iq3_xxs','iq3_s'):
        transforms[shaders+'mul_mat_vec_'+kind+'.comp']=[engine.skip_expert]
    patch=[]
    def emit(f,old,new):
        if not new.endswith('\n'):new+='\n'
        patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                    'a/'+f if old else '/dev/null','b/'+f))
    for f,ops in transforms.items():
        old=new=(ll/f).read_text()
        for op in ops:new=op(new)
        emit(f,old,new)
    f='ggml/include/ps5lm-ple244.hpp'
    if (ll/f).exists():raise ValueError('unexpected PLE cache header')
    emit(f,'',(here/'ple.hpp').read_text())
    f='ggml/include/ps5lm-expert244.hpp'
    if (ll/f).exists():raise ValueError('unexpected expert layout header')
    emit(f,'',ex.header())
    f='ggml/include/ps5lm-idle244.h'
    if (ll/f).exists():raise ValueError('unexpected presave header')
    emit(f,'',(here/'ps5lm-idle244.h').read_text())
    for src,name in [('trial.hpp','ps5lm-lora1.hpp'),('draft.inc','draft.inc')]:
        f='ggml/include/'+name
        if (ll/f).exists():raise ValueError(f+' already exists')
        emit(f,'',(here/'lora'/src).read_text())
    for name in ('engine','api','layout'):
        f='src/dsp244-'+name+'.inc'
        if (ll/f).exists():raise ValueError(f+' already exists')
        inc=here.parent/'gguf244/dspine-layout.inc' if name=='layout' else here/('dspine/'+name+'.inc')
        emit(f,'',inc.read_text())
    return ''.join(patch)

def cache_writer(s):
    # Channel, make_unique, cast and both destruction paths use the same type.
    if s.count('ps5lm::FtpWriter')!=5:raise ValueError('check cache writer ownership')
    s='#include "cache-writer244.hpp"\n'+s.replace('ps5lm::FtpWriter','storage244::CacheWriter')
    # Avoid connecting to ftpsrv on every new checkpoint after a confirmed
    # incompatibility. The original title route still owns non-profile paths.
    a='bool requires_title_posix_write(const char * path) {'
    s=lt.sub(s,a,a+'\n    if (storage244::CacheWriter::bypass(path)) return true;')
    a='if (ch.ftp.begin(path, 0, error)) {'
    s=lt.sub(s,a,'''if (!ch.ftp.prepare(path)) {
                ps5lm::log_line("cache244 route=title channel=%d reason=staging_unavailable\\n",channel);
                std::lock_guard<std::mutex> lock(ch.mu);
                ch.finish_call_locked(false,ftp_connected);
                return -1;
            }
            '''+a)
    a='if (!ftp->begin(path,0,error)) return 0;'
    s=lt.sub(s,a,'''if (!ftp->prepare(path)) {
                ps5lm::log_line("cache244 route=title checkpoint=1 reason=staging_unavailable\\n");
                return -1;
            }
            '''+a)
    a='const bool acknowledged = done->end(error);'
    s=lt.sub(s,a,'if (op==3) done->cancel_part();\n        '+a)

    if s.count('return -1;')!=7:raise ValueError('review native cache fallback')
    return s.replace('return -1;', 'return storage244::title_route(path);')

def apply_app(root):
    app=root/'ps5/app'
    h=(app/'profile11.hpp').read_text()
    h=lt.sub(h,'"PS5LM_APR236","expert projection pair adaptive early gap16 dense off legacy auto"',
               '"PS5LM_APR236","packed"')
    fields={}
    for k,v in options.items():
        previous,=re.findall('"'+k+'","([^"]+)"',h)
        fields[k]=previous
        h=lt.sub(h,'"'+k+'","'+previous+'"','"'+k+'","'+previous+' '+v+'"')
    sha= root/'third_party/llama.cpp/vendor/hash/sha256/sha256.c'
    vendor=sha.read_text().replace('#include "rotate-bits/rotate-bits.h"',
        '#include "../../third_party/llama.cpp/vendor/hash/rotate-bits/rotate-bits.h"').replace('#include "sha256.h"','')
    out={'profile11.hpp':page(h),'profile11.inc':modules(profile((app/'profile11.inc').read_text())),
         'package.hpp':lt.package((app/'package.hpp').read_text()),
         'dashboard.hpp':lt.dash_header((app/'dashboard.hpp').read_text()),
         'groups.inc':(app/'groups.inc').read_text().replace('Генерация и DFlash2','Генерация и модули').replace('Использовать черновую модель для предложения токенов.','X   Черновик DFlash2 или DSpine2 и доли LoRA.'),
         'dashboard.cpp':dashboard(lt.dashboard((app/'dashboard.cpp').read_text())),
         'main.cpp':lt.app(main((app/'main.cpp').read_text()))+'\n'+vendor,
         'context244.hpp':(here/'context244.hpp').read_text(),
         'stats.cpp':lt.stats((app/'stats.cpp').read_text()),
         'stats.hpp':lt.sub((app/'stats.hpp').read_text(),'    uint32_t ctx_used  = 0;',
                            '    std::string context244="—";\n    uint32_t ctx_used  = 0;'),
         'storage244.hpp':(here/'storage244.hpp').read_text(),
         'cache-writer244.hpp':(here/'cache-writer244.hpp').read_text(),
         'prompt_cache_writer.cpp':latency.writer(reliability.writer(cache_writer((app/'prompt_cache_writer.cpp').read_text()))),
         'link-settings.hpp':(here/'link-settings.hpp').read_text()}
    out['groups.inc']=lt.sub(out['groups.inc'],'Как обрабатывать повторяющиеся строки входа.',
        'PLE. mask — читать при подготовке маски. keep — удерживать повторные строки. keep-mask — оба режима.')
    # Keep packed in the signed profile. Exclude the fixed APR option from the
    # actual catalogue so navigation, group totals and rendering stay in sync.
    out['groups.inc']=lt.sub(out['groups.inc'],
        '    option2(4,"PS5LM_APR236","Порядок чтения экспертов из банка APR."),\n','')
    out['groups.inc']=lt.sub(out['groups.inc'],'nCatalog2==profile11::count+5+nGroups2',
        'nCatalog2==(profile11::count-1)+5+nGroups2').replace(
        'Разбивка расчёта и совмещение с чтением.',
        'Для 256 токенов overlap совмещает чтение с общим экспертом, slice делит FFN, both вычисляет попадания заранее.')
    out['auto24.hpp']=ex.once((app/'auto24.hpp').read_text(),'set("PS5LM_APR236","expert",',
                               'set("PS5LM_APR236","packed",')
    out['model_plan.hpp']=ex.once((app/'model_plan.hpp').read_text(),'std::string pkg_kind;',
                                   'std::string pkg_kind;\n    bool packed_main244=false;')
    out['model_plan.cpp']=ex.model_plan((app/'model_plan.cpp').read_text())
    out['package.hpp']=ex.package(out['package.hpp'])
    out['profile11.inc']=ex.profile(out['profile11.inc'])
    out['main.cpp']=ex.app(out['main.cpp'])
    data=json.loads((app/'sce_sys/param.json').read_text())
    title=data['localizedParameters']['en-US']
    suffix='' if os.environ['IQ_GRID_0109']=='enabled' else '-control'
    if title['titleName']!='PS5LM V24.3'+suffix:raise ValueError('unexpected release title')
    # Keep the application and Link protocol identities stable. The last
    # unnumbered title was Actions #60, contentVersion 01.011.000.
    number=int(os.environ['PS5LM_BUILD_NUMBER'])
    attempt=int(os.environ['PS5LM_BUILD_ATTEMPT'])
    if not (61<=number<=1048 and 1<=attempt<=1000):
        raise ValueError('review PS5LM build number range')
    version=f'01.{number-49:03d}.{attempt-1:03d}'
    if data['contentVersion']!='01.011.000' or data['masterVersion']!='01.00':
        raise ValueError('review upstream package version')
    data['contentVersion']=version
    retry=f'.r{attempt}' if attempt>1 else ''
    title['titleName']=f'PS5LM V24.4-A.{number}'+retry+suffix
    print('Title',title['titleName'],'contentVersion',version)
    out['sce_sys/param.json']=json.dumps(data,indent=2)+'\n'
    # Consume any reservation even on an intervening menu/failed launch.
    # Only the titleId-only entry may ask for fresh authorization, after PKG
    # discovery but before selecting a trial storage root or starting a model.
    out['sd-return.inc']=(here/'sd-return.inc').read_text()
    s=ex.once(out['main.cpp'],'    link_settings::Interface linkSettings;', '''    const auto &sdModel=initial18.model;
    if(local_screen && !menu2313 && full && title=="PPSA99575" &&
       initial18.error.empty() && !ltrial::inventory.overflow &&
       expert244::integrated && sdModel.packed_main244 &&
       link_settings::hex(ltrial::inventory.seal,32) && link_settings::hex(ltrial::catalog,64) &&
       link_settings::hex(expert244::main244.source_hash,64) &&
       sdModel.arch=="qwen4exp" && sdModel.n_embd==2048 && initial18.parts.size()==2 &&
       !sdModel.mmproj.empty() && sdModel.mmproj_bytes &&
       link_settings::sd1::absent(g_files.text_only)){
        linkSettings.sd.package=link_settings::digest({
            {"title",title},{"version","@VERSION@"},{"seal",ltrial::inventory.seal},
            {"packed",expert244::main244.source_hash},{"catalog",ltrial::catalog},
            {"projector",ltrial::hash(sdModel.mmproj)},{"bytes",std::to_string(sdModel.mmproj_bytes)}});
    }'''.replace('@VERSION@',version))
    a='    mkdir(data_root().c_str(), 0777);'
    s=ex.once(s,a,a+'''
    link_settings::Interface linkSettings;
    if(full)linkSettings.sd.collect(data_root());''')
    a='    const auto choice=local_screen?take_request_file(g_files.choice):std::string{};'
    s=ex.once(s,a,'''    const bool externalSD1=local_screen && full && link_settings::sd1::absent(g_files.choice);
'''+a)
    s=ex.once(s,'choice=="package",argc15,argv15);',
              'choice=="package",argc15,argv15,externalSD1 && choice.empty());')
    a='    if(linkSettings.active())ps5lm13::log("link_settings boot step=%s temporary=1",linkSettings.step.c_str());'
    s=ex.once(s,a,'''    if(linkSettings.sd.challenged && !link_settings::sd1::saved(profile)){
        notify("PS5LM: settings changed during SD return. Reopen normally.");
        return 1; // Never commit stale state over a concurrent menu change.
    }
'''+a)
    # A direct vision return cannot become a text-only session. Reject any
    # fallback before models.start and use the existing idle rollback path.
    s=ex.once(s,'if (access(g_files.text_only.c_str(), F_OK) == 0) {',
              'if (!linkSettings.sd.direct() && access(g_files.text_only.c_str(), F_OK) == 0) {')
    a='        if (!args.empty() && setenv("PS5LM_LOAD_BUFFERS"'
    s=ex.once(s,a,'''        if (linkSettings.sd.direct() &&
            (!commit11 || !linkSettings.sd.matches(profile) || !link_settings::sd1::saved(profile) ||
             ps5lm13::us()>=linkSettings.deadline ||
             std::find(args.begin(),args.end(),"--mmproj")==args.end()))args.clear();
'''+a)
    s=ex.once(s,'''            stats.set_state(ServerState::no_model);
        }
        stats.set_phase("");''','''            stats.set_state(linkSettings.sd.direct()?ServerState::failed:ServerState::no_model);
        }
        stats.set_phase("");''')
    out['main.cpp']=ex.once(s,'ServerState::loading && projector && restart_at == 0)',
                             'ServerState::loading && projector && restart_at == 0 && !linkSettings.sd.direct())')
    # settings.cpp and dashboard.cpp do not inherit main.cpp's GGML include path.
    # Forward to the shared header so draft.inc is resolved alongside it.
    if (app/'ps5lm-lora1.hpp').exists():raise ValueError('unexpected app module header')
    out['ps5lm-lora1.hpp']='#pragma once\n#include "../../third_party/llama.cpp/ggml/include/ps5lm-lora1.hpp"\n'
    for f,body in out.items():(app/f).write_text(body)
    return fields

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    patch=engine_patch(root)
    apply_app(root)
    with (root/'patches/0139-v24-4-a.patch').open('x') as out:out.write(patch)
