"""Import v23.2/3 Ready, preserving every selector. No device or paths in CI."""
import json,sys,os,re,shutil,tempfile,subprocess
from pathlib import Path
ci=Path(__file__).resolve().parent
base=ci.parent/'v12'
sys.path.insert(0,str(ci.parent/'v23'))
import menu
factory=ci/'menu-defaults.json'
entries=[
    ('Очередь APR','PS5LM_APR236','expert projection pair adaptive early gap16 dense off legacy'),
    ('Копирование APR','PS5LM_COPY236','auto stripe128 min256 workers2'),
    ('Строки PLE и токенов','PS5LM_ROWS236','unique two legacy'),
    ('Доли групп MoE','PS5LM_IQ236','base shift'),
    ('Расчёт MoE','PS5LM_FFN236','base overlap slice both'),
    ('Окно без черновика','PS5LM_WINDOW236','base two'),
    ('Кэш экспертов','PS5LM_CACHE236','base tail32 tail128 phase equal miss cost second protect profile'),
    ('Трасса экспертов','PS5LM_TRACE236','off sample'),
]
def capture(path):
    snap=json.loads(path.read_text())
    assert snap['phase']=='ready' and snap['version']==1
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        script=d/'menu_defaults.py'
        shutil.copyfile(base/script.name,script)
        s=(base/'profile.patch').read_text()
        extra=(ci.parent/'v22/app.patch').read_text()
        extra=re.sub(r'(?m)^\+    ,\{','+    {',extra)
        extra+='\n+    { "Проверка файлов модели","PS5LM_FILE_CHECK","Быстрый Полный",env }\n'
        old=json.loads((ci.parent/'v233/menu-defaults.json').read_text())
        assert len(old['menu'])==40
        if set(snap['menu'])==set(old['menu'])|{k for _,k,_ in entries}:
            extra+=''.join('+    { "'+label+'","'+k+'","'+choices+'",env }\n' for label,k,choices in entries)
            old['menu'].update({k:c.split()[0] for _,k,c in entries})
        (d/'profile.patch').write_text(s+'\n'+extra)
        (d/factory.name).write_text(json.dumps(old))
        subprocess.run([sys.executable,script,'--snapshot',path],check=True)
        result=json.loads((d/factory.name).read_text())
        assert result['menu']==snap['menu'] and result['ui']==snap['ui']
        for _,k,c in entries:result['menu'].setdefault(k,c.split()[0])
        factory.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
def edit(app):
    def sub(file,a,b):
        p=app/file
        s=p.read_text()
        if s.count(a)!=1:raise ValueError((file,a,s.count(a)))
        p.write_text(s.replace(a,b))
    check=',{ "Проверка файлов модели","PS5LM_FILE_CHECK","Быстрый Полный",env }'
    sub('profile11.hpp',check,check+''.join('\n    ,{ "'+label+'","'+k+'","'+c+'",env }' for label,k,c in entries))
    sub('profile11.inc','if (old==30 || old==39) {','if (old==30 || old==39 || old==40) {')
    menu.defaults=factory
    menu.import_menu('--header',app)
    for tag in ('V23.3 package:', 'V23.3 draft candidates=', 'boot version=23.3 grid='):
        sub('main.cpp',tag,tag.replace('23.3','23.6'))
    mark='const auto &mode=profile.active.at("--spec-type");'
    sub('main.cpp',mark,mark+'''
            setenv("PS5LM_SPEC236",mode.c_str(),1);
            // Two adjacent chunks are one native causal graph. Batch and save boundaries
            // remain with the scheduler. Never expand a speculative graph or a parallel slot.
            if(mode=="none" && profile.active.at("PS5LM_WINDOW236")=="two" &&
               profile.active.at("-np")=="1" && info.arch=="qwen4exp" && info.n_embd==2048){
                for(size_t n=0;n+1<args.size();++n)if(args[n]=="-ub" || args[n]=="--ubatch-size"){
                    int ub=boot11.number("-ub",0);
                    if(ub>=32 && ub<=256 && args[n+1]==std::to_string(ub)){
                        args[n+1]=std::to_string(2*ub);
                        ps5lm13::log("window236 nominal=%d max=%d draft=0",ub,ub*2);
                    }
                }
            }''')
    p=app/'sce_sys/param.json'
    obj=json.loads(p.read_text())
    title=obj['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert obj['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.3'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.6'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    p.write_text(json.dumps(obj,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='--snapshot':capture(Path(sys.argv[2]))
    else:edit(Path(sys.argv[1]))
