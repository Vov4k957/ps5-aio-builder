"""Stage A after the #49 profile migration. Do not promote model edits on a menu-only boot."""
from lora.overlay import sub

def profile(s):
    # Older #49 saves may have the mode only in pending. Carry that field
    # into the crash fallback, but only once the whole candidate is valid.
    s=sub(s,'if(valid_menu(candidate) && state(root,confirmed,confirmed,saved_ui24)) {','''auto fallback244=confirmed;
                    if(valid_menu(candidate))
                        fallback244.at("PS5LM_HEADLESS")=candidate.at("PS5LM_HEADLESS");
                    if(valid_menu(candidate) && valid_menu(fallback244) &&
                       state(root,fallback244,fallback244,saved_ui24)) {
                        confirmed=fallback244;''')
    s=sub(s,'Map next=active;', 'Map next=selected;')
    s=sub(s,'if(!valid_menu(next) || !state(root,confirmed,next,saved_ui24)) return false;', '''if(!valid_menu(next))return false;
    auto startup244=confirmed;
    startup244.at("PS5LM_HEADLESS")=next.at("PS5LM_HEADLESS");
    if(!valid_menu(startup244)||!state(root,startup244,next,saved_ui24))return false;
    confirmed=startup244;''')
    # Temporary boots have an early return inherited from v2315.
    s=sub(s,'if (!valid_menu(active) || !state(root,active,selected,saved_ui24)) return false;', '''if(!valid_menu(active)||!valid_menu(selected))return false;
    auto startup244=active;
    startup244.at("PS5LM_HEADLESS")=selected.at("PS5LM_HEADLESS");
    if(!valid_menu(startup244)||!state(root,startup244,selected,saved_ui24))return false;''')
    s=sub(s,'confirmed=active;\n    has_confirmed=true;', 'confirmed=startup244;\n    has_confirmed=true;')
    return sub(s,'{"boundary24","next_load"}','''{"boundary24","next_load"},{"build244","A"},
                      {"headless244",{{"saved",confirmed.at("PS5LM_HEADLESS")},
                                      {"requested",selected.at("PS5LM_HEADLESS")}}}''')

def main(s):
    s=sub(s,'screen_final::menu_only(choice,profile.active.at("PS5LM_HEADLESS")=="off")',
            'screen_final::menu_only(choice,profile.selected.at("PS5LM_HEADLESS")=="off")')
    s=sub(s,'    const auto plan24=profile11::resolve24(profile.active);','''    ps5lm13::log("build244 stage=A protocol=Link1 base=49 local=%d menu=%d override=%d requested=%d saved=%d temporary=%d",
        int(local_screen),int(menu2313),int(!choice.empty()),int(profile.selected.at("PS5LM_HEADLESS")=="on"),
        int(profile.confirmed.at("PS5LM_HEADLESS")=="on"),int(profile.temporary15));
    const auto plan24=profile11::resolve24(profile.active);''')
    a='const bool slow2313=n%60==30;'
    s=sub(s,a,a+'''
        if(linkSettings.prefix.running){
            auto &reader=linkSettings.prefix;
            reader.tick(!restart_at && serving && live.state==ServerState::ready &&
                !ltrial::prefix_hint.started.load() &&
                req.kind==Dashboard::Request::none && !linkSettings.active() &&
                ps5lm13::stats().task.load()<0 && ps5lm::heap_requests_in_flight()==0);
            if(!reader.running)ps5lm13::log("warm244 state=%s tokens=%zu bytes=%llu",
                reader.result,reader.files.tokens,(unsigned long long)reader.bytes);
        }''')
    for a in ('boot version=24.3 grid=','V24.3 package:','V24.3 draft candidates='):
        s=sub(s,a,a.replace('24.3','24.4-A'))
    return s

def page(s):
    # Keep the existing small windows and the 256K endpoint after the 20K steps.
    sizes = (16, 32, 64, 96, *range(128, 256, 20), 256)
    tokens = ' '.join(str(k * 1024) for k in sizes)
    s=sub(s,'"-c","16384 32768 65536 98304 131072 262144"',f'"-c","{tokens}"')
    s=s.replace('"DFlash2","--spec-type"','"DFlash2 и LoRA","--spec-type"')
    s=sub(s,'Map effective,edit;', 'Map effective,edit;\n    std::string weights244{};')
    s=sub(s,'Map confirmed, active, selected;', 'Map confirmed, active, selected;\n    std::string confirmed244,active244,selected244;')
    s=sub(s,'return Page{active,{}};', 'return Page{active,{},selected244};')
    s=sub(s,'struct Profile {', 'bool full_read244(const std::string &root,bool &menu);\nstruct Profile {')
    return s

def dashboard(s):
    # Format the label only. Menu state, argv and Link all use exact token counts.
    a='static std::string menu_text_final(const std::string &key,const std::string &value){'
    return sub(s,a,a+'''
    if(key=="-c"){
        const int tokens=std::atoi(value.c_str());
        if(tokens>0 && tokens%1024==0)
            return std::to_string(tokens/1024)+"K ("+value+")";
    }''')

def modules(s):
    s='#include "ps5lm-lora1.hpp"\n'+s
    s=s.replace('n>16384','n>262144').replace('body.size()>16384','body.size()>262144')
    s=sub(s,'static bool state(','''bool full_read244(const std::string &root,bool &menu){
    // A hint for the early notification only. Profile::open still owns startup.
    menu=false;
    try{
        const auto raw=read_menu(root+"/menu-state.json");
        if(raw.empty())return false;
        auto j=Json::parse(raw);
        for(auto key:{"confirmed","pending"})if(j.contains(key)&&j.at(key).is_object()&&
            j.at(key).contains("PS5LM_HEADLESS"))menu=j.at(key).at("PS5LM_HEADLESS")=="off";
        for(auto key:{"confirmed","pending"})if(j.contains(key)&&
            j.at(key).value("PS5LM_FILE_CHECK",std::string("Быстрый"))!="Быстрый")return true;
    }catch(...){return true;}
    return false;
}
static Json tap244(const std::string &weights,bool enabled){
    if(enabled&&ltrial::valid(weights))for(size_t i=0;i<ltrial::modules.size();++i){
        const auto &m=ltrial::modules[i];
        const int n=ltrial::get(weights,i);
        if(m.draft&&n)return Json{{"id",m.sha},{"mode",ltrial::mode(n)},{"source",ltrial::source(m,n)},
                                  {"origin",m.origin},{"causal",m.causal}};
    }
    return nullptr;
}
static Json inventory244(){
    Json list=Json::array();
    for(const auto &m:ltrial::modules)list.push_back({
        {"id",m.sha},{"kind",m.draft?"draft":"lora"},{"label",m.label},
        {"file",m.path.substr(m.path.find_last_of('/')+1)},{"bytes",m.bytes},
        {"tap",m.tap},{"tap_origin",m.origin},{"causal",m.causal},
        {"pairs",m.pairs},{"split",m.split},{"blocked",m.reason}});
    return list;
}
static bool state(''')
    s=sub(s,'const Map &next,const Map &ui) {','''const Map &next,const Map &ui,
                  const std::string &wgood,const std::string &wnext) {
    if(!ltrial::valid(wgood)||!ltrial::valid(wnext)||wgood[0]>'1'||wnext[0]>'1')return false;''')
    s=sub(s,'if (next!=good) j["pending"]=next;', '''j["catalog244"]=ltrial::catalog;
    j["good244"]=wgood;
    if (next!=good||wnext!=wgood){
        j["pending"]=next;
        j["pending244"]=wnext;
    }''')
    s=sub(s,'    confirmed=factory_menu();','''    confirmed=factory_menu();
    confirmed244=active244=selected244=ltrial::startup_weights(confirmed);''')
    s=sub(s,'if(valid_menu(good)) { confirmed=good; has_confirmed=true; }','''if(valid_menu(good)) {
                    const bool same=j.value("catalog244",std::string{})==ltrial::catalog;
                    auto saved=same?j.value("good244",std::string{}):std::string{};
                    if(!same && j.contains("catalog244")){
                        recovered=true;
                        j.erase("pending");
                        reason18="PS5LM · Состав PKG изменился. Проверьте модули по умолчанию.";
                    }
                    const bool usable=ltrial::valid(saved) && saved[0]<='1';
                    if(usable && ltrial::draft(saved).empty())good.at("--spec-type")="none";
                    if(!usable || !ltrial::compatible(saved,good)){
                        saved=ltrial::startup_weights(good);
                        if(same)recovered=true;
                    }
                    confirmed244=saved;confirmed=good;has_confirmed=true;
                }''')
    a='auto candidate=upgrade22(j.at("pending").get<Map>());'
    s=sub(s,a,a+'''
                    auto mix=j.value("pending244",confirmed244);
                    const bool valid244=valid_menu(candidate)&&ltrial::compatible(mix,candidate)&&mix[0]<='1';''')
    s=sub(s,'if(preview && valid_menu(candidate)){','''if(preview && valid244){
                        active244=confirmed244;selected244=mix;''')
    s=sub(s,'if(valid_menu(candidate))\n                        fallback244','if(valid244)\n                        fallback244')
    s=sub(s,'if(valid_menu(candidate) && valid_menu(fallback244)','if(valid244 && valid_menu(fallback244)')
    s=sub(s,'confirmed=fallback244;', 'confirmed=fallback244;active244=selected244=mix;')
    s=sub(s,'active=selected=confirmed;', 'active=selected=confirmed;active244=selected244=confirmed244;')
    for args,weights in [
        ('fallback244,fallback244,saved_ui24','confirmed244,confirmed244'),
        ('fallback,fallback,saved_ui24','active244,active244'),
        ('startup244,next,saved_ui24','confirmed244,p.weights244'),
        ('startup244,selected,saved_ui24','active244,selected244'),
        ('active,active,live_ui24','active244,active244'),
        ('confirmed,selected,ui','confirmed244,selected244')]:
        s=sub(s,'state(root,'+args+')','state(root,'+args+','+weights+')')
    s=sub(s,'if(!valid_menu(next))return false;', 'if(!valid_menu(next)||!ltrial::compatible(p.weights244,next))return false;')
    s=sub(s,'selected=next;', 'selected=next;selected244=p.weights244;')
    s=sub(s,'confirmed=startup244;\n    has_confirmed=true;', 'confirmed=startup244;confirmed244=active244;\n    has_confirmed=true;')
    s=sub(s,'confirmed=active;temporary15=false;', 'confirmed=active;confirmed244=active244;temporary15=false;')
    s=sub(s,'const auto plan=resolve24(selected);',"""auto plan=resolve24(selected);
    if(phase=="ready" && selected==active && selected244==active244){
        ltrial::trial.storage(plan.live.at("--cache-disk"),plan.live.at("--sys-cache-dir"),
                              plan.live.at("--slot-save-path"));
    }""")
    return sub(s,'{"build244","A"}','''{"build244","A"},{"linkSettings",{{"version",1},{"schema","A3"},{"settings",70},{"lease",true}}},
                      {"warmPrefix244",phase=="ready" && selected==active && selected244==active244 && ltrial::trial.warm_prefix},
                      {"slotStream244",phase=="ready" && selected==active && selected244==active244 &&
                          ltrial::trial.slot_stream_eligible},
                      {"catalog244",ltrial::catalog},{"modules244",inventory244()},
                      {"loraMaxPct244",ltrial::max_lora_pct},
                      {"tap244",tap244(selected244,selected.at("--spec-type")=="draft-dflash2")},
                      {"runningTap244",tap244(active244,active.at("--spec-type")=="draft-dflash2")},
                      {"weights244",selected244},{"running244",active244},{"saved244",confirmed244}''')
