// SPDX-License-Identifier: GPL-3.0-or-later
#include "settings.hpp"
#include <nlohmann/json.hpp>
#include <cassert>
#include <filesystem>
#include <fstream>
using namespace profile11;
int main(int argc,char**argv){
    assert(argc==3);
    const auto input=nlohmann::json::parse(std::ifstream(argv[1]));
    const auto expected=input.at("menu").get<Map>();
    assert(expected.size()==64 && factory_menu()==expected && valid_menu(expected));
    char temp[]="/tmp/ps5lm-v23-XXXXXX";
    assert(mkdtemp(temp));
    const auto state=std::filesystem::path(temp)/"menu-state.json";
    auto boot=[&](){Profile p;p.open(temp);return p;};
    auto fresh=boot();
    assert(fresh.active==expected && !fresh.recovered && !fresh.trial);
    auto legacy=nlohmann::json::parse(std::ifstream(argv[2])).at("menu").get<Map>();
    assert(legacy.size()==59);
    for(auto &kv:legacy)kv.second=expected.at(kv.first);
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",legacy}};
    assert(boot().active==expected && !boot().recovered);
    legacy.at("PS5LM_CACHE236")="tail32";
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",legacy}};
    auto customized=expected;
    customized.at("PS5LM_CACHE236")="tail32";
    assert(boot().active==customized);
    legacy.at("PS5LM_CACHE236")=expected.at("PS5LM_CACHE236");
    for(int i=58;i>=40;--i)assert(legacy.erase(entries[i].key)==1);
    assert(legacy.size()==40);
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",legacy}};
    assert(boot().active==expected);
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
    page.apply("PS5LM_FILE_CHECK",expected.at("PS5LM_FILE_CHECK"));
    page.apply("PS5LM_HEADLESS","off");
    auto updated=expected;updated.at("PS5LM_HEADLESS")="off";
    assert(p.stage(page));
    auto trial=boot();
    assert(trial.trial && trial.active==updated);
    assert(boot().active==previous);
    auto retry=boot();assert(retry.stage(page));auto confirm=boot();
    assert(confirm.commit() && boot().active==updated && !boot().trial);
    std::filesystem::remove_all(temp);
}
