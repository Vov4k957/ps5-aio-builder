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
    s=sub(s,'    const auto plan24=profile11::resolve24(profile.active);','''    ps5lm13::log("build244 stage=A protocol=24 base=49 local=%d menu=%d override=%d requested=%d saved=%d temporary=%d",
        int(local_screen),int(menu2313),int(!choice.empty()),int(profile.selected.at("PS5LM_HEADLESS")=="on"),
        int(profile.confirmed.at("PS5LM_HEADLESS")=="on"),int(profile.temporary15));
    const auto plan24=profile11::resolve24(profile.active);''')
    for a in ('boot version=24.3 grid=','V24.3 package:','V24.3 draft candidates='):
        s=sub(s,a,a.replace('24.3','24.4-A'))
    return s
