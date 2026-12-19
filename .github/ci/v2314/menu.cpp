// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <filesystem>
#include <fstream>
#include <set>
#include "navigation.inc"
using namespace profile11;
using Json = nlohmann::json;

int main(int argc, char **argv) {
    constexpr auto key = "PS5LM_LOAD_BUFFERS";
    static_assert(count==65 && key2(key)==64);
    static_assert(nCatalog2 <= int(sizeof(SettingCategory{}.rows)/sizeof(SettingRow)));
    assert(argc==2);
    const auto factory=factory_menu();
    assert(valid_menu(factory));
    auto legacy=Json::parse(std::ifstream(argv[1])).at("menu").get<Map>();
    assert(legacy.size()==64);
    for (unsigned mask=0;mask<(1u<<nGroups2);++mask) {
        auto view=view2(0,mask);
        std::set<int> ids;
        for(int i=0;i<view.count;++i) {
            const auto & r=view.rows[i];
            int start=first11(0,i,mask);
            assert(start<=i && i<start+page11);
            if(!r.header) assert(ids.insert(int(r.id)).second);
        }
        assert(ids.count(int(Setting::config11)+key2(key))==unsigned(expanded2(mask,0)));
    }
    const auto choices=Page{}.choices(entries[key2(key)]);
    assert((choices==Lines{"2x2","4x1"}));
    std::filesystem::create_directory("profile");
    auto boot=[](bool preview=false){ Profile p; p.open("profile",preview); return p; };
    const char *path="profile/menu-state.json";
    auto fresh=boot();
    assert(fresh.active==factory && fresh.prepare_first_draft());
    assert(boot().active.at(key)=="4x1");
    legacy.at("PS5LM_CACHE236")="tail32";
    auto wide=legacy, base=legacy;
    wide[key]="2x2";
    base[key]="4x1";
    assert(valid_menu(wide) && valid_menu(base));
    assert(server_args(wide,"/data")==server_args(base,"/data"));
    for (const auto & m:{wide,base}) {
        auto envs=environment(m);
        assert(std::count(envs.begin(),envs.end(),std::string(key)+"="+m.at(key))==1);
    }
    Json original={{"version",1},{"confirmed",legacy}};
    std::ofstream(path)<<original;
    auto preview=boot(true);
    assert(preview.active==base && preview.selected==wide && !preview.trial);
    assert(Json::parse(std::ifstream(path))==original);
    auto first=boot();
    assert(first.active==wide && first.trial);
    auto restored=boot(); // interrupted before Ready
    assert(restored.active==base && !restored.trial);
    auto edit=restored.page();
    edit.apply(key,"3x3");
    assert(!restored.stage(edit));
    edit.apply(key,"2x2");
    assert(restored.stage(edit));
    auto trial=boot();
    assert(trial.trial && trial.active==wide && trial.commit());
    auto ready=boot();
    assert(ready.active==wide && !ready.trial);
    edit=ready.page();
    edit.apply(key,"4x1");
    assert(ready.stage(edit) && boot(true).selected==base);
    auto reverse=boot();
    assert(reverse.active==base && reverse.trial && reverse.commit());
    auto last=boot();
    assert(last.active==base && last.publish("ready",true,true,false,2,false));
    assert(Json::parse(std::ifstream("profile/menu-snapshot.json")).at("menu")==base);
    auto pending=legacy;
    pending.at("PS5LM_SEED")="109";
    original["pending"]=pending;
    std::ofstream(path)<<original;
    auto migrated=boot();
    pending[key]="2x2";
    assert(migrated.trial && migrated.active==pending && boot().active==base);
    auto broken=wide;
    broken.erase("PS5LM_KPOOL"); // 64 keys, wrong schema
    std::ofstream(path)<<Json{{"version",1},{"confirmed",broken}};
    assert(boot().recovered && boot().active==factory);
    std::puts("4096 menu masks, migration, staged edits, Ready and rollback OK");
}
