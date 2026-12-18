"""Migrate the complete block 1 menu. Never acquire a console profile in CI."""
from pathlib import Path
import json, os, sys, tempfile
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu
sys.path.insert(0,str(ci.parent/'v236'))
import app as previous

entries=[
    ('Предзапись при отказах','PS5LM_RECORD2','base filter'),
    ('Порог QSA','PS5LM_QSA2','base dense 8 12 16 24'),
    ('Группы QSA на вводе','PS5LM_PREFILL2','base group'),
    ('Индексатор QSA','PS5LM_INDEX2','base tiles64'),
    ('Порядок проекций','PS5LM_PACK2','base qkv linear both'),
    ('Выход DFlash2','PS5LM_HEAD2','base mask'),
    ('Снимки GDN и свёртки','PS5LM_STATE2','base single narrow both'),
    ('Выборка без черновика','PS5LM_SAMPLE2','base verify topk'),
    ('Повтор кода','PS5LM_REPEAT2','off probe try'),
    ('Объединение top-k MoE','PS5LM_ROUTER2','base separate'),
    ('Счётчики маршрутизатора','PS5LM_DETAIL2','base layers'),
]
factory=ci/'menu-defaults.json'
def capture(path):
    # Use the pinned v12 validator with the full, published v23.6 schema.
    snap=json.loads(path.read_text())
    if snap.get('phase')!='ready' or set(snap['menu'])!=set(json.loads(previous.factory.read_text())['menu']):
        raise ValueError("Expected a complete Ready snapshot from V23.6")
    with tempfile.TemporaryDirectory() as td:
        previous.factory=Path(td)/'menu-defaults.json'
        previous.capture(path)
        data=json.loads(previous.factory.read_text())
    assert data['menu']==snap['menu'] and data['ui']==snap['ui'] and len(data['menu'])==48
    data['menu'].update({k:s.split()[0] for _,k,s in entries})
    factory.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')

def edit(path):
    def change(name,old,new):
        p=path/name
        s=p.read_text()
        if s.count(old)!=1:raise ValueError((name,old,s.count(old)))
        p.write_text(s.replace(old,new))
    def line(e):
        return ',{ "%s","%s","%s",env }'%e
    tail=line(previous.entries[-1])
    change('profile11.hpp',tail,tail+''.join('\n    '+line(e) for e in entries))
    change('profile11.inc','old==39 || old==40)','old==39 || old==40 || old==48)')
    menu.defaults=factory
    menu.import_menu('--header',path)
    for old in ('V23.6 package:', 'V23.6 draft candidates=', 'boot version=23.6 grid='):
        change('main.cpp',old,old.replace('23.6','23.10'))
    hook='setenv("PS5LM_SPEC236",mode.c_str(),1);'
    change('main.cpp',hook,hook+'''
            const auto & sample2310=profile.active.at("PS5LM_SAMPLE2");
            if (sample2310=="verify" && mode=="none") {
                setenv("LLAMA_BACKEND_SAMPLING_CHECKS","verify",1);
            } else if (sample2310=="topk" && mode=="none") {
                setenv("LLAMA_BACKEND_SAMPLING_CHECKS","1",1);
            } else {
                setenv("LLAMA_BACKEND_SAMPLING_CHECKS","",1);
            }''')
    meta=path/'sce_sys/param.json'
    params=json.loads(meta.read_text())
    title=params['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert params['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.6'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.10'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    meta.write_text(json.dumps(params,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='--snapshot':capture(Path(sys.argv[2]))
    else:edit(Path(sys.argv[1]))
