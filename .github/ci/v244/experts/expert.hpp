// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <cstddef>
#include <atomic>
#include <string>
#include <map>
#include <stdexcept>
namespace expert244 {
constexpr const char *iq2_hash="@SOURCE_SHA@";
constexpr uint64_t iq2_offsets[40][3]={
@OFFSETS@
};
struct Layout244 {
    bool iq4;
    uint64_t source_bytes,payload_bytes;
    constexpr uint64_t width(unsigned il,unsigned p)const{
        if(iq4)return 1024ULL*(p==2?576:544);
        return 1024ULL*(p==2?(il<24?392:440):(il<32?328:392));
    }
    constexpr uint64_t stride(unsigned il)const{return 2*width(il,0)+width(il,2);}
    constexpr uint64_t start(unsigned il)const{
        if(iq4)return 256ULL*il*stride(il);
        return 256ULL*((il<24?il:24)*stride(0)+
            (il<=24?0:il<32?il-24:8)*stride(24)+(il>32?il-32:0)*stride(32));
    }
    constexpr uint64_t base(unsigned il,unsigned p)const{return start(il)+p*width(il,0);}
};
inline constexpr Layout244 iq2_s{false,@IQ2_BYTES@ULL,@IQ2_PAYLOAD@ULL};
inline constexpr Layout244 iq4_xs{true,@FIRST_SIZE@ULL,@PAYLOAD@ULL};
static_assert(iq2_s.start(40)==iq2_s.payload_bytes && iq4_xs.start(40)==iq4_xs.payload_bytes);
// The app freezes these before launching the server. No user-provided paths.
inline bool integrated=false;
// Installed before server startup. Only logical metadata and ordinary offsets
// remain in RAM. The 120 streamed tensors keep their source identities.
struct Main244 {
    Layout244 layout{};
    std::string logical,source_hash;
    uint64_t original[40][3]{};
    std::map<std::string,uint64_t> regular;
    uint64_t data=0,bytes=0;
};
inline Main244 main244;

inline std::string ple_path,source_path;
inline bool is_main(const std::string &name){return integrated && name==source_path;}
inline std::atomic<bool> attached{false},apr_ready{false};
inline std::atomic<unsigned> mapped[40]{};
inline bool ready(){
    if(!integrated || !attached.load() || !apr_ready.load())return false;
    for(auto &layer:mapped)if(layer.load()!=7)return false;
    return true;
}
inline const char *status(){
    return !integrated?"base":ready()?"packed":"loading";
}
template<class Source,class Tensor>
inline void map(unsigned il,unsigned p,Source &src,const Tensor *t){
    if(!integrated || il>=40)return;
    const auto &layout=main244.layout;
    if(!attached.load() || !main244.data || !layout.payload_bytes || src.step244 || p>=3 ||
       src.file!=0 || src.offs!=main244.original[il][p] ||
       t->ne[0]!=(p==2?512:2048) || t->ne[1]!=(p==2?2048:512) ||
       t->ne[2]!=256 || t->ne[3]!=1 || t->nb[2]!=layout.width(il,p))
        throw std::runtime_error("Swift expert source differs from verified layout");
    src.offs=main244.data+layout.base(il,p);src.step244=layout.stride(il);
    mapped[il].fetch_or(1u<<p);
}
}
