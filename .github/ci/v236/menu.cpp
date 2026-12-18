// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <filesystem>
#include <fstream>
using namespace profile11;
int main(int argc,char**argv){
    assert(argc==2);
    const auto input=nlohmann::json::parse(std::ifstream(argv[1]));
    const auto expected=input.at("menu").get<Map>();
    assert(expected.size()==48 && factory_menu()==expected && valid_menu(expected));
    char temp[]="/tmp/ps5lm-v23-XXXXXX";
    assert(mkdtemp(temp));
    const auto state=std::filesystem::path(temp)/"menu-state.json";
    auto boot=[&](){Profile p;p.open(temp);return p;};
    auto fresh=boot();
    assert(fresh.active==expected && !fresh.recovered && !fresh.trial);
    auto legacy=expected;
    for(auto it=legacy.begin();it!=legacy.end();){
        if(it->first.ends_with("236"))it=legacy.erase(it);else ++it;
    }
    assert(legacy.size()==40);
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",legacy}};
    assert(boot().active==expected && !boot().recovered);
    legacy.erase("PS5LM_FILE_CHECK");
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",legacy}};
    assert(boot().active==expected);
    auto previous=expected;
    previous.at("PS5LM_FILE_CHECK")="Полный";
    previous.at("PS5LM_SEED")=expected.at("PS5LM_SEED")=="random"?"42":"random";
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",previous}};
    auto p=boot();
    assert(p.active==previous && !p.recovered);
    auto page=p.page();
    page.apply("PS5LM_SEED",expected.at("PS5LM_SEED"));
    page.apply("PS5LM_FILE_CHECK","Быстрый");
    assert(p.stage(page));
    auto trial=boot();
    assert(trial.trial && trial.active==expected);
    assert(boot().active==previous);
    std::filesystem::remove_all(temp);
}
