// SPDX-License-Identifier: MIT
#pragma once
#include "ps5lm-v23.h"
#include <array>
#include <ctime>
#include <limits>
#include <unordered_map>
#include <stdexcept>

namespace block236 {
using U=ps5lm13::U;
using ps5lm13::us;
using ps5lm22::is;
constexpr size_t MiB=1u<<20;
struct Options {
    bool old=is("PS5LM_APR236","legacy"), off=is("PS5LM_APR236","off"),
         plain=is("PS5LM_APR236","projection"), pair=is("PS5LM_APR236","pair"),
         adaptive=is("PS5LM_APR236","adaptive"), dense=is("PS5LM_APR236","dense"),
         gap=is("PS5LM_APR236","gap16"), shortwave=is("PS5LM_APR236","early"),
         rows=!is("PS5LM_ROWS236","legacy"), ways=is("PS5LM_ROWS236","two"),
         stripe=is("PS5LM_COPY236","stripe128"), small=is("PS5LM_COPY236","min256"),
         two=is("PS5LM_COPY236","workers2"),
         overlap=is("PS5LM_FFN236","overlap")||is("PS5LM_FFN236","both"),
         slice=is("PS5LM_FFN236","slice")||is("PS5LM_FFN236","both"),
         shifted=is("PS5LM_IQ236","shift"), profile=is("PS5LM_CACHE236","profile"),
         forecast=is("PS5LM_CACHE236","protect"), admit=is("PS5LM_CACHE236","second"),
         loan=is("PS5LM_CACHE236","phase"), equal=is("PS5LM_CACHE236","equal"),
         miss=is("PS5LM_CACHE236","miss"), cost=is("PS5LM_CACHE236","cost"),
         tail32=is("PS5LM_CACHE236","tail32"),tail128=is("PS5LM_CACHE236","tail128"),
         trace=is("PS5LM_TRACE236","sample");
    bool policy() const {return profile||forecast||admit||loan||equal||miss||cost||tail32||tail128;}
};
inline const Options &opt(){static const Options cfg;return cfg;}
struct Stats {
    U busy=0, duplicate=0, promoted=0, planned=0, sent=0, avoided=0, collisions=0, copyB=0,
      id_us=0, id_B=0, id_compact=0, hot=0, partial=0, cold=0, victim_us=0, protectedN=0,
      iq=0, other=0, early=0, slices=0, same=0, rows=0, skipped=0, scan_us=0, hits=0,
      late=0, probe=0, matched=0, slack=0, window=0, count=0, exposure=0, loaned=0, returned=0, id_copy_us=0, id_sync_us=0, after_miss_us=0, after_miss_B=0, single=0, multi=0;
};
inline thread_local Stats meter[5];
inline Stats &stats(){return meter[ps5lm22::index()];}
struct Span {
    uint16_t file; uint64_t lo,hi;
    size_t size()const{return size_t(hi-lo);}
    bool contains(const Span &b)const{return file==b.file && lo<=b.lo && hi>=b.hi;}
    bool operator<(const Span &b)const{return file!=b.file?file<b.file:lo<b.lo;}
};
inline bool align(uint16_t file,uint64_t off,size_t len,uint64_t end,size_t page,Span &r){
    if(!len || off>end || len>end-off || end<page-1 || off+len>UINT64_MAX-(page-1))return false;
    r={file,off&~uint64_t(page-1),(off+len+page-1)&~uint64_t(page-1)};
    return r.hi<=end;
}
inline bool join(uint64_t lo,uint64_t end,uint64_t next,uint64_t last,uint64_t gap,size_t limit){
    return (next<=end || next-end<=gap) && std::max(end,last)-lo<=limit;
}
// Ordered disjoint spans. Capacity is charged only for the union actually submitted.
struct Plan {
    std::vector<Span> parts,tmp;
    size_t used=0;
    void clear(){parts.clear();used=0;}
    bool add(Span r,size_t limit){
        auto a=parts.begin();
        while(a!=parts.end() && (a->file<r.file || (a->file==r.file && a->hi<r.lo)))++a;
        auto b=a;
        size_t cost=used;
        for(;b!=parts.end() && b->file==r.file && b->lo<=r.hi;++b){
            r.lo=std::min(r.lo,b->lo);r.hi=std::max(r.hi,b->hi);cost-=b->size();
        }
        if(cost>limit||r.size()>limit-cost)return false;
        used=cost+r.size();
        a=parts.erase(a,b);parts.insert(a,r);return true;
    }
    // Try a whole group first. Only then fill the remaining space with useful fragments.
    bool group(const Span *s,size_t n,size_t cap){
        if(n<2)return n && add(*s,cap);
        tmp=parts;auto old=used;
        for(size_t i=0;i<n;++i)if(!add(s[i],cap)){parts.swap(tmp);used=old;return false;}
        return true;
    }
};
struct Owner {
    enum Stage {free,reading,copying,ready,compute};
    U generation=0,epoch=0; uint32_t id=0; Stage state=free;
    void take(U tag,uint32_t cmd){
        if(state==reading||state==copying||state==compute)throw std::logic_error("APR busy");
        ++generation;epoch=tag;id=cmd;state=reading;
    }
    bool finish(U token,uint32_t cmd,bool ok){
        if(token!=generation||cmd!=id||state!=reading)return false;
        state=ok?ready:free;return ok;
    }
    void release(){state=free;}
};
template<class Bank> int choose(const Bank *banks,int current,int n) {
    int oldest=-1;
    for(int i=1;i<=n;++i){
        const int b=(current+i)%n;
        if(banks[b].pending)continue;
        if(!banks[b].valid)return b;
        if(oldest<0)oldest=b;
    }
    return oldest;
}
struct Rows {
    std::unordered_map<int64_t,size_t> first;
    std::vector<std::pair<size_t,size_t>> scatter;
    bool unique(int64_t key,size_t row){
        if(!opt().rows)return true;
        auto hit=first.emplace(key,row);
        if(hit.second)return true;
        scatter.emplace_back(row,hit.first->second);return false;
    }
    void restore(uint8_t *data,size_t width)const{
        for(auto x:scatter)std::memcpy(data+x.first*width,data+x.second*width,width);
        stats().avoided+=scatter.size();stats().copyB+=width*scatter.size();
    }
};
// Forecast and demand never share a counter. Decay only completed request history.
struct History {
    static constexpr size_t N=64*256;
    struct Entry {uint16_t uses=0, repeat=0;uint32_t wait=0;};
    using Table=std::array<Entry,N>;
    struct Head {U magic,key,when,check;};
    std::vector<Table> saved,delta;
    U key=0,stamp=0;
    static void zero(std::vector<Table> &v){v.clear();v.resize(4);}
    static U hash(const std::vector<Table>&v){
        U x=1469598103934665603ULL;
        auto p=reinterpret_cast<const unsigned char*>(v.data());
        for(size_t i=0;i<v.size()*sizeof(Table);++i)x=(x^p[i])*1099511628211ULL;
        return x;
    }
    static U signature(U seed){
        if(!seed)return 0;
        for(auto k:{"LLAMA_GATE_INP_QUANT","PS5LM_KPOOL","PS5LM_SHADOW","PS5LM_HINTS","PS5LM_SPEC236"}){
            const char *p=std::getenv(k);if(p)while(*p)seed=(seed^uint8_t(*p++))*1099511628211ULL;
            seed=(seed^255)*1099511628211ULL;
        }
        return seed;
    }
    void start(U pkg,const char *file){
        U k=signature(pkg);
        zero(delta);
        if(k==key && k && (!stamp || (U(std::time(nullptr))>=stamp && U(std::time(nullptr))-stamp<7*86400)))return;
        key=k;stamp=0;zero(saved);
        if(!k)return;
        auto f=std::fopen(file,"rb");if(!f)return;
        Head h{};auto now=std::time(nullptr);
        bool good=std::fread(&h,sizeof h,1,f)==1 && h.magic==0x23600001 && h.key==key &&
            now>0 && h.when<=U(now) && U(now)-h.when<7*86400 &&
            std::fread(saved.data(),sizeof(Table),4,f)==4 && std::fgetc(f)==EOF &&
            !std::ferror(f) && h.check==hash(saved);
        std::fclose(f);
        if(!good)zero(saved);else stamp=h.when;
    }
    unsigned score(int phase,int k)const{
        if(!key || unsigned(k)>=N || phase<1||phase>4)return 0;
        auto &r=saved[phase-1][k];return r.repeat>=2 && r.wait>0?1:0;
    }
    void note(int phase,int k,bool miss,U wait){
        if(!key || unsigned(k)>=N || phase<1||phase>4)return;
        auto &x=delta[phase-1][k];auto &old=saved[phase-1][k];
        if(miss && (x.uses||old.uses) && x.repeat<65535)++x.repeat;
        if(x.uses<65535)++x.uses;
        if(miss)x.wait=uint32_t(std::min<U>(UINT32_MAX,U(x.wait)+wait));
    }
    void commit(const char *file){
        if(!key)return;
        for(int p=0;p<4;++p)for(size_t i=0;i<N;++i){
            auto &a=saved[p][i];auto &b=delta[p][i];
            a.uses=uint16_t(std::min(65535,7*a.uses/8+b.uses));
            a.repeat=uint16_t(std::min(65535,7*a.repeat/8+b.repeat));
            a.wait=uint32_t(std::min<U>(UINT32_MAX,7ULL*a.wait/8+b.wait));
        }
        auto now=std::time(nullptr);
        if(now<=0||U(now)<stamp+60)return;
        std::string tmp=std::string(file)+".tmp";
        Head h{0x23600001,key,U(now),hash(saved)};
        auto f=std::fopen(tmp.c_str(),"wb");if(!f)return;
        bool ok=std::fwrite(&h,sizeof h,1,f)==1 && std::fwrite(saved.data(),sizeof(Table),4,f)==4;
        if(std::fclose(f)==0 && ok && !std::rename(tmp.c_str(),file))stamp=U(now);
        else std::remove(tmp.c_str());
    }
};
inline History history;
constexpr auto path="/data/PS5LM/demand-236.bin";
inline thread_local U active=0,accepted=0;
inline thread_local U routeGeneration=0,missMap=0;
inline thread_local int depth=0;
inline thread_local U lastMiss=0,lastBytes=0,lastEpoch=0;
inline thread_local int lastPhase=0;
inline void submitted(U bytes){
    lastMiss=bytes?us():0;lastBytes=bytes;lastEpoch=active;lastPhase=ps5lm22::index();
}
inline void synchronized(){
    if(lastMiss && active && lastEpoch==active && lastPhase==ps5lm22::index()){
        stats().after_miss_us+=us()-lastMiss;stats().after_miss_B+=lastBytes;
    }
    lastMiss=0;
}
inline void begin(){
    lastMiss=0;accepted=0;active=ps5lm23::epoch();++routeGeneration;missMap=0;depth=0;
    for(auto &m:meter)m={};
    if(opt().profile && ps5lm23::owns(active))history.start(ps5lm22::fingerprint.load(),path);
}
inline void finish(bool valid){
    if(valid && active && ps5lm23::owns(active)){
        for(int i=0;i<5;++i){
            const auto &s=meter[i];
            if(!s.count&&!s.sent&&!s.avoided&&!s.id_B&&!s.iq&&!s.other)continue;
            ps5lm13::log("block236 phase=%d calls=%llu busy=%llu dedup=%llu promote=%llu plan_B=%llu sent_B=%llu rows_saved=%llu conflicts=%llu scatter_B=%llu ids_us=%llu ids_B=%llu compact_B=%llu hot=%llu partial=%llu cold=%llu victim_us=%llu soft=%llu iq=%llu mm=%llu early=%llu slices=%llu reuse=%llu rows=%llu cap=%llu scan_us=%llu pf_hit_B=%llu late=%llu probe=%llu useful=%llu gap_B=%llu paired=%llu exposed_us=%llu loan=%llu return=%llu sync_id_us=%llu copy_id_us=%llu miss_window_us=%llu miss_weight_B=%llu single=%llu multi=%llu",
                i,s.count,s.busy,s.duplicate,s.promoted,s.planned,s.sent,s.avoided,s.collisions,s.copyB,s.id_us,s.id_B,s.id_compact,s.hot,s.partial,s.cold,s.victim_us,s.protectedN,s.iq,s.other,s.early,s.slices,s.same,s.rows,s.skipped,s.scan_us,s.hits,s.late,s.probe,s.matched,s.slack,s.window,s.exposure,s.loaned,s.returned,s.id_sync_us,s.id_copy_us,s.after_miss_us,s.after_miss_B,s.single,s.multi);
        }
        if(opt().profile && history.key)history.commit(path);
    }
    active=0; ++routeGeneration;
}
} // namespace block236

namespace block236 {
// Optional bounded sample. Store expert indexes and GGUF offsets, never input tokens or paths.
// Only the first few passes per phase are kept; analysis requires a matching completion footer.
template<class S,class T>
void trace(int il,int group,int slots,int k,const std::vector<int32_t>&ids,const std::vector<int32_t>&miss,
           const S &sources,const T &weights){
    if(sources.empty()||sources.size()!=weights.size()||sources.size()>4||k<=0||ids.empty()||
       ids.size()%size_t(k) || ids.size()>4096 || !ps5lm22::fingerprint.load())return;
    auto &m=stats();
    if(m.count>160 || ps5lm22::written>48*MiB)return;
    const auto task=ps5lm23::request.task;
    ps5lm22::row("R6\t%d\t%llu\t%llu\t%d\t%d\t%d\t%d\t%d",task,active,ps5lm22::fingerprint.load(),
        ps5lm22::index(),il,group,slots,k);
    for(size_t i=0;i<sources.size();++i)
        ps5lm22::row("%c%u:%llu:%zu",i?',':'\t',unsigned(sources[i].file),U(sources[i].offs),size_t(weights[i]->nb[2]));
    ps5lm22::row("\t");
    auto dump=[](const auto &values){
        char str[513];size_t j=0;constexpr auto digits="0123456789abcdef";
        for(auto e:values){
            str[j++]=digits[(unsigned(e)>>4)&15];str[j++]=digits[unsigned(e)&15];
            if(j==512){str[j]=0;ps5lm22::row("%s",str);j=0;}
        }
        str[j]=0;ps5lm22::row("%s",str);
    };
    dump(miss);
    ps5lm22::row("\t");
    dump(ids);
    ps5lm22::row("\n");
}
// Content of a dynamic map is a shader input. Only commands specialized on a
// particular mask include it in their key. A normal command reads it after the fence.
template<class Graph> U signature(const Graph *g){
    U h=active^U(uintptr_t(g))^U(ps5lm22::index());
    auto put=[&](U x){h=(h^x)*1099511628211ULL;};
    static const bool pool=is("PS5LM_KPOOL","on");
    put(pool);put(U(g->n_nodes));
    for(int i=0;i<g->n_nodes;i++){
        const auto *t=g->nodes[i];
        auto add=[&](const auto *v){
            if(!v){put(0);return;}
            put(U(uintptr_t(v->data)));put(U(uintptr_t(v->buffer)));put(U(v->type));
            for(int j=0;j<4;++j){put(U(v->ne[j]));put(U(v->nb[j]));}
        };
        add(t);put(U(t->op));
        for(auto *v:t->src){if(!v)break;add(v);}
    }
    return h;
}
} // namespace block236
