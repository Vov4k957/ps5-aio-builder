// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <cstddef>
#include <atomic>
#include <string>
#include <string_view>
#include <map>
#include <stdexcept>
namespace expert244 {
constexpr const char *iq2_hash="@SOURCE_SHA@";
constexpr uint64_t iq2_offsets[40][3]={
@OFFSETS@
};
enum class Profile244 { none, iq2, iq4, ud35_base, swift_q2_legacy, ud35_full01 };
struct Layout244 {
    Profile244 profile;
    uint64_t source_bytes,payload_bytes;
    const char *label;
    constexpr bool iq4()const{return profile==Profile244::iq4;}
    constexpr bool xl()const{
        return profile==Profile244::ud35_base || profile==Profile244::swift_q2_legacy ||
               profile==Profile244::ud35_full01;
    }
    // GGML wire IDs. check.inc checks these against the pinned engine enums.
    constexpr unsigned kind(unsigned il,unsigned p)const{
        if(iq4())return p==2?12:23;
        if(xl())return p!=2?18:((il>=16 && il<24)||il>=32?23:21);
        return p==2?(il<24?18:21):(il<32?22:18);
    }
    constexpr uint64_t width(unsigned il,unsigned p)const{
        // 4096 blocks per projection per expert. Never infer type from length.
        const auto k=kind(il,p);
        return 4096ULL*(k==22?82:k==18?98:k==21?110:k==23?136:144);
    }
    constexpr uint64_t stride(unsigned il)const{return 2*width(il,0)+width(il,2);}
    constexpr uint64_t start(unsigned il)const{
        uint64_t bytes=0;
        for(unsigned i=0;i<il;++i)bytes+=256ULL*stride(i);
        return bytes;
    }
    constexpr uint64_t base(unsigned il,unsigned p)const{return start(il)+p*width(il,0);}
    constexpr bool accepts(unsigned il,unsigned p,unsigned type,uint64_t nb2)const{
        return profile!=Profile244::none && il<40 && p<3 &&
               type==kind(il,p) && nb2==width(il,p);
    }
    template<class Source,class Tensor>
    constexpr bool relocate(unsigned il,unsigned p,uint64_t data,uint64_t original,
                            Source &src,const Tensor *t)const{
        if(!data || data%4096 || !payload_bytes || !t || src.step244 || src.file!=0 ||
           src.offs!=original || !accepts(il,p,unsigned(t->type),t->nb[2]) ||
           t->ne[0]!=(p==2?512:2048) || t->ne[1]!=(p==2?2048:512) ||
           t->ne[2]!=256 || t->ne[3]!=1)return false;
        src.offs=data+base(il,p);
        src.step244=stride(il);
        return true;
    }
};
inline constexpr Layout244 iq2_s{Profile244::iq2,@IQ2_BYTES@ULL,@IQ2_PAYLOAD@ULL,"IQ2_S"};
inline constexpr Layout244 iq4_xs{Profile244::iq4,@FIRST_SIZE@ULL,@PAYLOAD@ULL,"IQ4_XS"};
inline constexpr Layout244 q2_base{Profile244::ud35_base,16161538144ULL,13270777856ULL,"UD-Q2_K_XL-base-v35"};
inline constexpr Layout244 q2_swift{Profile244::swift_q2_legacy,16161538016ULL,13270777856ULL,"Swift-v2-Q2_K_XL-20261216"};
// The 90 projections change the logical digest, not the Unsloth directory.
inline constexpr Layout244 q2_full01{Profile244::ud35_full01,q2_base.source_bytes,
                                    q2_base.payload_bytes,"Swift-v2-UD-Q2_K_XL-v35-full-01"};
static_assert(q2_full01.start(40)==q2_full01.payload_bytes);
static_assert(iq2_s.start(40)==iq2_s.payload_bytes && iq4_xs.start(40)==iq4_xs.payload_bytes &&
              q2_base.start(40)==q2_base.payload_bytes && q2_swift.start(40)==q2_swift.payload_bytes);

inline constexpr uint64_t xl_bytes=16161598976ULL;
inline constexpr uint64_t iq2_bytes=14020136448ULL;
inline constexpr uint64_t data_start=11067392ULL;
constexpr bool known_size(uint64_t bytes){
    return bytes==iq2_bytes || bytes==@PACKED_SIZE@ULL || bytes==xl_bytes;
}
constexpr bool ple_shape(uint64_t bytes,uint64_t data,uint64_t offset,uint64_t length,
                         unsigned type,int64_t x,int64_t y,int64_t z,int64_t w){
    return data==192 && offset==0 && length==@PLE_BYTES@ULL && bytes==192+length &&
           type==20 && x==128 && y==160003584 && z==1 && w==1;
}
// Pinned logical first shard, physical header and original header, respectively.
// Header hashes include directory and padding, never tensor data. All three
// sizes agree. Only base and full-01 share the original tensor offsets.
constexpr const Layout244 *xl_profile(uint64_t bytes,std::string_view source,
                                      std::string_view packed,std::string_view logical){
    if(bytes!=xl_bytes)return nullptr;
    if(source=="ba1ed0ef5fb65487e798b3cda07960e525329a6de4f99370507962f0cf124e70" &&
       packed=="4a132057115d62cef9891f80c063bf2272e2c88ee93eaa5cf9f8b2a4a75f98b2" &&
       logical=="2769eb306ec68649a04acc90ed23395138715c1bf36727c37693c1f87ee33a51")return &q2_base;
    if(source=="6d0180d9aaa58d45e02812fbe0d8dbf6a4a0da922eafc7e691f5530e84ca4c2a" &&
       packed=="5160a34326369a83591056e2f154de959c5cdef29f1a2d7f40eccf9a4ad94480" &&
       logical=="17f95d1dff0e9ba79e47a44581d17e1a84e0f8b10aeb1bf6b15b54e7a1295800")return &q2_swift;
    // Run 53000253971. The physical file hash is checked at distribution.
    // The full scan reconstructs the logical shard and checks the separate PLE.
    if(source=="f58a5a1d846be44e82adda3b341237e99f04957be185304ac89cc7358e52055c" &&
       packed=="671f7ac882ef39529cfe44c0e6d766b2b1573ce4edaa5caed2920c6be9e75be2" &&
       logical=="2769eb306ec68649a04acc90ed23395138715c1bf36727c37693c1f87ee33a51")return &q2_full01;
    return nullptr;
}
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
    if(!attached.load() || p>=3 ||
       !main244.layout.relocate(il,p,main244.data,main244.original[il][p],src,t))
        throw std::runtime_error("Swift expert source differs from verified layout");
    mapped[il].fetch_or(1u<<p);
}
}
