"""Apply A after #49 in a disposable runner and repack the existing S24 client."""
from pathlib import Path
import difflib,json,os,re,shutil,sys,tempfile,zipfile
import engine,paired
from lora import overlay as lt
from profile import profile,main,page,modules
from update_s24 import install as client_patch
here=Path(__file__).resolve().parent
options={'PS5LM_CACHE236':'lrfu','PS5LM_APR236':'budget1 budget2','PS5LM_PAIR_FINAL':'guard244 index244'}

def engine_patch(root):
    ll=root/'third_party/llama.cpp'
    if 'PS5V24.3 run=' not in (ll/'ggml/include/ps5lm-v13.h').read_text():
        raise ValueError('expected pinned post-0138 protocol')
    transforms={
        'src/models/qwen4exp.cpp':[lt.graph],
        'src/llama-graph.cpp':[lt.experts,engine.graph],
        'src/llama-moe-cache.cpp':[engine.moe],
        'src/llama-model.cpp':[engine.model],
        'src/llama-context.cpp':[lt.capture,engine.context],
        'ggml/include/ps5lm-block2.h':[engine.block],
        'ggml/include/ps5lm-block236.h':[engine.phase],
        'tools/server/ps5lm-identity232.hpp':[lt.identity],
        'tools/server/server-context.cpp':[lt.server,paired.server,engine.server,engine.slot],
        'tools/server/ps5lm-view233.hpp':[lt.view],
        'tools/server/ps5lm-ssd.hpp':[paired.ssd],
        'tools/server/server-slot-sched.cpp':[paired.scheduler],
    }
    patch=[]
    def emit(f,old,new):
        if not new.endswith('\n'):new+='\n'
        patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                    'a/'+f if old else '/dev/null','b/'+f))
    for f,ops in transforms.items():
        old=new=(ll/f).read_text()
        for op in ops:new=op(new)
        emit(f,old,new)
    for src,name in [('trial.hpp','ps5lm-lora1.hpp'),('draft.inc','draft.inc')]:
        f='ggml/include/'+name
        if (ll/f).exists():raise ValueError(f+' already exists')
        emit(f,'',(here/'lora'/src).read_text())
    return ''.join(patch)

def apply_app(root):
    app=root/'ps5/app'
    h=(app/'profile11.hpp').read_text()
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
         'groups.inc':(app/'groups.inc').read_text().replace('Генерация и DFlash2','Генерация, DFlash2 и LoRA').replace('Использовать черновую модель для предложения токенов.','X   Выбор DFlash2 и процентов LoRA из PKG.'),
         'dashboard.cpp':lt.dashboard((app/'dashboard.cpp').read_text()),
         'main.cpp':lt.app(main((app/'main.cpp').read_text()))+'\n'+vendor,
         'sweep15.hpp':lt.sweep((app/'sweep15.hpp').read_text())}
    data=json.loads((app/'sce_sys/param.json').read_text())
    title=data['localizedParameters']['en-US']
    suffix='' if os.environ['IQ_GRID_0109']=='enabled' else '-control'
    if title['titleName']!='PS5LM V24.3'+suffix:raise ValueError('unexpected release title')
    title['titleName']='PS5LM V24.4-A'+suffix
    out['sce_sys/param.json']=json.dumps(data,indent=2)+'\n'
    for f,body in out.items():(app/f).write_text(body)
    return fields

def package(path,original):
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        with zipfile.ZipFile(path) as z:
            for f in z.namelist():
                if Path(f).name!=f:raise ValueError('unexpected client layout')
                z.extract(f,folder)
        client_patch(folder)
        lt.client(folder)
        schema=folder/'schema.tsv'
        s=schema.read_text()
        for k,v in options.items():
            old=k+'\t'+original[k]
            s=lt.sub(s,old,old+' '+v)
        schema.write_text(s)
        for name in ['trial244.py','slot244.py','request244.mjs','observe244.py','MODELS.md']:
            shutil.copyfile(here/name,folder/name)
        report=folder/'report24.py'
        body=report.read_text()
        body=lt.sub(body,'    return tasks,marks','''        for field in ("phase","reason","result","src"):
            v=fields.get(field)
            if ev in ("moe","boundary","read","disk") and v and re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]*",v):
                tasks[k][ev][-1][field]=v
    return tasks,marks''')
        body=lt.sub(body,'    return dict(seq=c.get(','''    from observe244 import task_report
    extra=task_report(t,c,valid)
    valid=valid and not extra['issues']
    return dict(stageA=extra,seq=c.get(''')
        report.write_text(body)
        with zipfile.ZipFile(path.with_suffix('.part'),'x',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(folder.iterdir()):z.write(p,p.name)
        os.replace(path.with_suffix('.part'),path)
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    patch=engine_patch(root)
    fields=apply_app(root)
    package(Path(sys.argv[2]),fields)
    with (root/'patches/0139-v24-4-a.patch').open('x') as out:out.write(patch)
