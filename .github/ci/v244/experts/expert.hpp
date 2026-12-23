// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <cstddef>
#include <atomic>
#include <string>
#include <stdexcept>
namespace expert244 {
constexpr uint64_t source_bytes=14020075488ULL, packed_bytes=11458842624ULL;
constexpr const char *filename="@FILENAME@";
constexpr const char *source_hash="@SOURCE_SHA@";
constexpr uint64_t original[40][3]={
@OFFSETS@
};
constexpr unsigned char header[4096]={@HEADER@};
constexpr uint64_t width(unsigned il,unsigned p){
    return 1024ULL*(p==2?(il<24?392:440):(il<32?328:392));
}
constexpr uint64_t stride(unsigned il){return 2*width(il,0)+width(il,2);}
constexpr uint64_t start(unsigned il){
    return 4096ULL+256ULL*((il<24?il:24)*stride(0)+
        (il<=24?0:il<32?il-24:8)*stride(24)+(il>32?il-32:0)*stride(32));
}
constexpr uint64_t base(unsigned il,unsigned p){return start(il)+p*width(il,0);}
static_assert(start(40)==packed_bytes,"Swift layout");
constexpr uint16_t file_id=2; // accepted only for an exact 2-part Swift, checked before append
// The app freezes these before launching the server. No user-provided paths.
inline bool available=false,enabled=false;
inline std::string path,source_path;
inline std::atomic<bool> attached{false},apr_ready{false};
inline std::atomic<unsigned> mapped[40]{};
inline bool ready(){
    if(!enabled || !attached.load() || !apr_ready.load())return false;
    for(auto &layer:mapped)if(layer.load()!=7)return false;
    return true;
}
inline const char *status(bool requested){
    return !requested?"base":ready()?"packed":enabled?"loading":"fallback";
}
template<class Source,class Tensor>
inline void map(unsigned il,unsigned p,Source &src,const Tensor *t){
    if(!enabled || il>=40)return;
    if(!attached.load() || p>=3 || src.file!=0 || src.offs!=original[il][p] ||
       t->ne[0]!=(p==2?512:2048) || t->ne[1]!=(p==2?2048:512) ||
       t->ne[2]!=256 || t->ne[3]!=1 || t->nb[2]!=width(il,p))
        throw std::runtime_error("Swift expert source differs from verified layout");
    src.file=file_id;src.offs=base(il,p);src.step244=stride(il);
    mapped[il].fetch_or(1u<<p);
}
}
