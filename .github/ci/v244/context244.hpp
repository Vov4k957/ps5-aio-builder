// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <cstdint>
#include <string>
// stats.cpp is built with the dashboard's include paths.
#include "../../third_party/llama.cpp/vendor/nlohmann/json.hpp"

namespace context244 {
// Reuse the normal /slots poll. Each slot has its own capacity. Select the
// fullest active one, or the fullest retained one when the server is idle.
inline std::string usage(const std::string &slots){
    if(slots.empty())return "—";
    const auto list=nlohmann::json::parse(slots,nullptr,false);
    if(!list.is_array())return "—";
    uint64_t used=0,cap=0;
    bool busy=false;
    for(const auto &slot:list){
        if(!slot.is_object())continue;
        const auto n=slot.find("n_prompt_tokens"),c=slot.find("n_ctx");
        if(n==slot.end()||c==slot.end()||!n->is_number_unsigned()||!c->is_number_unsigned())continue;
        // prompt.tokens already contains accepted output. Never add n_decoded.
        const auto size=c->get<uint64_t>();
        if(!size||size>UINT32_MAX)continue;
        const auto count=std::min(n->get<uint64_t>(),size);
        const auto processing=slot.find("is_processing");
        const bool active=processing!=slot.end()&&*processing==true;
        if(!cap||(active&&!busy)||(active==busy&&count*cap>used*size)){
            used=count;cap=size;busy=active;
        }
    }
    if(!cap)return "—";
    const auto pct=used*100/cap;
    if(used&&!pct)return "<1%";
    return std::to_string(pct)+"%";
}
}
