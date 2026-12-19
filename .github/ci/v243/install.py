"""Apply PS5LM 24.1-3 on the checked 23.16 tree. No edits to previous releases."""
from pathlib import Path
import os,json,re,shutil,sys
here=Path(__file__).resolve().parent
ci=here.parent
sys.path.insert(0,str(ci/'v23'))
import menu
menu.defaults=here/'menu-defaults.json'
def sub(s,old,new,n=1):
    if s.count(old)!=n:raise ValueError((old,s.count(old),n))
    return s.replace(old,new)

def app24(app):
    menu.import_menu('--header',app)
    ph=app/'profile11.hpp';pi=app/'profile11.inc'
    keys=re.findall(r'"([^"]+)"',(here/'auto.hpp').read_text().split('joint24[]={')[1].split('};')[0])
    assert len(set(keys))==10
    s=ph.read_text()
    for k in keys:
        match,=re.findall(r'"'+re.escape(k)+r'","([^"]+)"',s)
        assert 'auto' not in match.split()
        s=sub(s,'"'+k+'","'+match+'"','"'+k+'","'+match+' auto"')
    s=sub(s,'bool temporary15=false;','''bool temporary15=false;
    Map saved_ui24,live_ui24;
    bool promote24();
    bool save_ui24(const Map &ui);''')
    ph.write_text(s)
    shutil.copy(here/'auto.hpp',app/'auto24.hpp')
    s=sub(pi.read_text(),'namespace profile11 {','#include "auto24.hpp"\nnamespace profile11 {')
    s=sub(s,'    return m.at("--cache-disk")', '''    const auto resolved=resolve24(m).live;
    if(m.at("-b")!="auto" && std::atoi(m.at("-b").c_str())<std::atoi(resolved.at("-ub").c_str()))return false;
    return m.at("--cache-disk")''')
    s=sub(s,'const Map &good,const Map &next) {','const Map &good,const Map &next,const Map &ui) {')
    s=sub(s,'    if (next!=good)','    if(valid_ui24(ui)) j["ui24"]=ui;\n    if (next!=good)')
    s=sub(s,'    temporary15=false;','    temporary15=false;saved_ui24.clear();live_ui24.clear();')
    s=sub(s,'                auto good=upgrade22','''                if(j.contains("ui24")){
                    auto ui=j.at("ui24").get<Map>();
                    if(valid_ui24(ui))saved_ui24=live_ui24=ui;
                }
                auto good=upgrade22''')
    s,n=re.subn(r'(?<!\w)state\(root,(\w+),(\w+)\)',r'state(root,\1,\2,saved_ui24)',s)
    assert n==4,n
    s=sub(s,'bool Profile::stage(','''bool Profile::promote24(){
    if(!temporary15 || !has_confirmed || trial || recovered || active!=selected ||
       !valid_menu(active) || !valid_ui24(live_ui24) || !state(root,active,active,live_ui24))return false;
    saved_ui24=live_ui24;confirmed=active;temporary15=false;return true;
}
bool Profile::save_ui24(const Map &ui){
    if(temporary15||trial||!valid_ui24(ui)||!state(root,confirmed,selected,ui))return false;
    saved_ui24=live_ui24=ui;return true;
}
bool Profile::stage(''')
    s=sub(s,'    return store_menu(root+"/menu-snapshot.json"', '''    const auto plan=resolve24(selected);
    return store_menu(root+"/menu-snapshot.json"''')
    s=sub(s,'{"menu",selected},{"ui",ui}', '''{"menu",selected},{"ui",ui},{"effective24",plan.live},
                      {"reason24",plan.why},{"boundary24","next_load"}''')
    pi.write_text(s)
    sw=(app/'sweep15.hpp').read_text()
    sw=sw[:sw.index('inline bool permit(')]+(here/'controller.inc').read_text()+sw[sw.index('// Do not block on special files'):sw.index('struct Control {')]+(here/'control.inc').read_text()
    (app/'sweep15.hpp').write_text('#include "auto24.hpp"\n'+sw)
    path=app/'dashboard.cpp'
    s=sub(path.read_text(),'#include "groups.inc"','#include "groups.inc"')
    s='#include "auto24.hpp"\n'+s
    s=sub(s,'    if(value=="auto")return "Авто";','''    if(value=="auto"&&profile11::joint_key24(key))return "auto";
    if(value=="auto")return "Авто";''')
    s=sub(s,'const auto value=menu_text_final(key,value11(settings_,ix));','''auto value=menu_text_final(key,value11(settings_,ix));
            if(value=="auto" && profile11::joint_key24(key)){
                auto request=settings_.config11.effective;
                for(const auto &kv:settings_.config11.edit)request[kv.first]=kv.second;
                if(request.size()==profile11::count){
                    auto plan=profile11::resolve24(request);
                    value+=" > "+menu_text_final(key,plan.live.at(key))+" (старт)";
                }
            }''')
    path.write_text(s)
    pool=app/'pool23.hpp'
    s='#include <chrono>\n#include <utility>\n'+pool.read_text()
    s=sub(s,'    int error=0;', '''    int error=0;
    unsigned diff=0,before_ranges=0;
    Bytes before=0,before_largest=0,first_us=0,second_us=0;
    bool reordered=false;''')
    inc=(here/'pool.inc').read_text()
    j=inc.index('template<class Query>')
    s=sub(s,'template<class Query> View walk(int64_t total,Query &query,unsigned budget){',
        inc[:j]+'template<class Query> View walk(int64_t total,Query &query,unsigned budget,Record24 *rec=nullptr){')
    s=sub(s,'        ++v.ranges;', '        if(rec&&!rec->add(Bytes(at),len)){v.error=-1;return v;}\n        ++v.ranges;')
    s=s[:s.index('template<class Query> View sample(')]+inc[j:]+s[s.index('struct Layout {'):]
    pool.write_text(s)
    main=app/'main.cpp'
    s=main.read_text()
    for a in ('boot version=23.16 grid=','V23.16 package:', 'V23.16 draft candidates='):
        s=sub(s,a,a.replace('23.16','24.3'))
    s=sub(s,'    sweep15::Control sweep;', '''    auto settings24=load_settings(g_files.settings.c_str());
    if(profile.saved_ui24.empty())profile.saved_ui24=profile.live_ui24=profile11::read_ui24(settings24);
    sweep15::Control sweep;''')
    s=sub(s,'    const auto boot11=profile.page();','''    const auto plan24=profile11::resolve24(profile.active);
    const profile11::Page boot11{plan24.live,{}};
    for(const auto &kv:plan24.why)
        ps5lm13::log("auto24 key=%s requested=auto live=%s reason=%s boundary=load",
            kv.first.c_str(),plan24.live.at(kv.first).c_str(),kv.second.c_str());''')
    s=sub(s,'profile11::environment(profile.active)','profile11::environment(plan24.live)')
    s=sub(s,'profile11::server_args(profile.active,data_root())','profile11::server_args(profile11::resolve24(profile.active).live,data_root())')
    s=sub(s,'    models.settings = load_settings(g_files.settings.c_str());\n    models.settings.config11=boot11;', '''    models.settings=settings24;
    profile11::apply_ui24(models.settings,profile.live_ui24);
    models.settings.config11=profile.page();''')
    s=sub(s,'            if (was.config11 != dash.settings().config11) {','''            if(profile.temporary15){
                // Local action cancels a trial. Never write transient fields to settings.json.
                dash.set_settings(was);sweep.deadline=0;
                notify("PS5LM: возврат временного профиля");
            } else if (was.config11 != dash.settings().config11) {''')
    s=sub(s,'                if (!save_settings(g_files.settings.c_str(), models.settings)) {',
          '                if (!profile.save_ui24(profile11::read_ui24(models.settings))) {')
    s=sub(s,'                save_settings(g_files.settings.c_str(), models.settings);',
          '                if(!profile.temporary15)save_settings(g_files.settings.c_str(), models.settings);')
    s=sub(s,'                const auto &m23=ps5lm13::memory();','''                if(ready_sample16 || poolView23.reordered || poolView23.error==-4)
                    ps5lm13::log("walk24 a_us=%llu b_us=%llu before_B=%llu before_max=%llu before_ranges=%u diff=%u reordered=%d rc=%d",
                        poolView23.first_us,poolView23.second_us,poolView23.before,poolView23.before_largest,
                        poolView23.before_ranges,poolView23.diff,int(poolView23.reordered),poolView23.error);
                const auto &m23=ps5lm13::memory();''')
    s=sub(s,'            if(sweep.poll(profile,ps5lm13::us(),idle15,failed15,free15)){','''            const bool trial24=sweep.active();
            const bool reload24=sweep.poll(profile,ps5lm13::us(),idle15,failed15,free15);
            if(trial24&&!sweep.active()){
                export_menu("ready");ps5lm13::log("profile24 promoted=1");
            }
            if(reload24){''')
    main.write_text(s)
    param=app/'sce_sys/param.json'
    obj=json.loads(param.read_text());title=obj['localizedParameters']['en-US']
    suffix='' if os.environ['IQ_GRID_0109']=='enabled' else '-control'
    assert title['titleName']=='PS5LM V23.16'+suffix and os.environ['PS5LM_VARIANT']=='V24.3'+suffix
    title['titleName']='PS5LM V24.3'+suffix
    param.write_text(json.dumps(obj,indent=2)+'\n')

if __name__=='__main__':
    if sys.argv[1]=='--snapshot':
        sys.path.insert(0,str(ci/'v2314'))
        import profile
        menu.defaults=here/'menu-defaults.json'
        profile.capture(Path(sys.argv[2]),Path(sys.argv[3]))
    else:app24(Path(sys.argv[1])/'ps5/app')
