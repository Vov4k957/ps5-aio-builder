"""Migrate complete menu snapshots only. Default to metadata-assisted verification."""
from pathlib import Path
import json,os,sys
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu

def edit(app):
    def replace(path,old,new):
        p=app/path
        s=p.read_text()
        if s.count(old)!=1:raise ValueError((path,old,s.count(old)))
        p.write_text(s.replace(old,new))
    a="inline bool publish_parts(const Package & pkg) {"
    replace("package.hpp",a,a+'''
    if(pkg.parts.empty() || ::setenv("PS5LM_PART_COUNT",std::to_string(pkg.parts.size()).c_str(),1))return false;''')
    for tag in ['package:', 'draft candidates=']:
        replace('main.cpp','V23.1 '+tag,'V23.2 '+tag)
    replace('main.cpp','boot version=23.1 grid=','boot version=23.2 grid=')
    anchor=',{ "Профиль весов","PS5LM_QUANT","stats off sample",env }'
    replace('profile11.hpp',anchor,anchor+'''
    ,{ "Проверка файлов модели","PS5LM_FILE_CHECK","Быстрый Полный",env }''')
    replace('profile11.inc','''// Migrate only the complete V21 schema. Keep partial/corrupt V22
    // configurations invalid so the normal trial rollback still applies.
    constexpr int old=count-9;
    if (m.size()==size_t(old)) {''','''// Only complete V21 and V22/V23.1 menus are eligible.
    const int old=int(m.size());
    if (old==30 || old==39) {''')
    menu.defaults=ci/'menu-defaults.json'
    menu.import_menu('--header',app)
    p=app/'sce_sys/param.json'
    obj=json.loads(p.read_text())
    title=obj['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert obj['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.1'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.2'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    p.write_text(json.dumps(obj,indent=2)+'\n')
if __name__=='__main__':edit(Path(sys.argv[1]))
