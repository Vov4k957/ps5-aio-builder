// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <mutex>
#include <thread>
#include <string>
#include <vector>
namespace policy232 {
using U=unsigned long long;
inline U now(){return U(std::chrono::duration_cast<std::chrono::microseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());}
struct Window {
    U v[256]{}, n=0;
    void add(U x){v[n++%256]=x;}
    U p95()const{
        if(!n)return 0;
        U t[256];size_t m=std::min<U>(n,256),k=(95*m-1)/100;
        std::copy_n(v,m,t);std::nth_element(t,t+k,t+m);return t[k];
    }
};
struct Intervals {
    std::atomic<U> writes{0},profiles{0},last{0},postponed{0},delay{0};
    std::atomic<bool> limit{false};
    std::mutex lock;
    Window idle,busy,profile;
    U tested=0,baseline=0;
    void clear(){
        std::lock_guard<std::mutex> g(lock);
        idle={};busy={};profile={};last=0;postponed=0;delay=0;limit=false;tested=baseline=0;
    }
    void sample(U us,U w,U p){
        last.store(now(),std::memory_order_relaxed);
        std::lock_guard<std::mutex> g(lock);
        if((p&1)||p!=profiles.load()){profile.add(us);return;}
        if((w&1)||w!=writes.load())busy.add(us);else idle.add(us);
        if(idle.n>=baseline+64 && busy.n>=tested+64){
            const U lo=idle.p95(),hi=busy.p95();
            if(hi>lo+std::max<U>(500,lo/2))limit=true;
            else if(hi<=lo+std::max<U>(250,lo/4))limit=false;
            tested=busy.n;baseline=idle.n;
        }
    }
    size_t chunk(bool optional,size_t requested){
        if(!optional || !limit.load())return requested;
        auto t=now();
        if(t-last.load()<1500){
            std::this_thread::sleep_for(std::chrono::microseconds(250));
            ++postponed;delay+=now()-t;
        }
        return std::min<size_t>(requested,256u<<10);
    }
};
inline Intervals io;
inline thread_local bool optional=false;
struct Option {
    bool old=optional;
    explicit Option(bool set){optional=set;}
    ~Option(){optional=old;}
};
// One serialized checkpoint writer, plus an independent synchronous TSV writer.
struct Writing {
    std::atomic<U> *seq;
    Writing(std::atomic<U> &s,bool active):seq(active?&s:nullptr){if(seq)++*seq;}
    void finish(){if(seq){++*seq;seq=nullptr;}}
    ~Writing(){finish();}
};
enum Kind { live,ram,ssd,sys,rollback,prefill,park,count };
struct Rate {
    U qty=0,us=0,n=0;
    void add(U q,U elapsed){
        if(!q||!elapsed)return;
        if(n>=32){qty/=2;us/=2;n/=2;}
        qty+=q;us+=elapsed;++n;
    }
    double cost(U q)const{return !q?0:n>=3 && qty?double(q)*double(us)/double(qty):-1;}
};
struct Estimate {double us=-1; bool measured=false;};
// Server scheduler only. Clear on each model reload and change of writing policy.
// Bytes for SSD include the integrity pass. RAM is charged per full sequence token.
struct Prices {
    Rate rates[count]{};
    U profile=0;
    bool limited=false;
    void reset(U fp){
        for(auto&r:rates)r={};
        profile=fp;limited=io.limit.load();
    }
    void sync(){if(limited!=io.limit.load())reset(profile);}
    void note(Kind k,U qty,U us){sync();rates[k].add(qty,us);}
    Estimate estimate(Kind k,U input,U past,U units,U point,U leaving)const{
        if(!profile || !past || input<=past || limited!=io.limit.load())return {};
        const auto a=rates[prefill].cost(input-past);
        const auto b=k==live?0:rates[k].cost(units);
        const auto c=rates[rollback].cost(point);
        const auto d=rates[park].cost(leaving);
        if(a<0 || b<0 || c<0 || d<0 || (k!=live && !units))return {};
        return {a+b+c+d,true};
    }
};
inline Prices prices;
struct Candidate {
    Kind kind=live; U units=0,point=0;
    template<class Rank> Estimate time(const Rank&r,U input,U leaving)const{
        return r.past<=0?Estimate{}:prices.estimate(kind,input,U(r.past),units,point,kind==live?0:leaving);
    }
};
template<class Rank>
bool better(const Rank&r,const Candidate&a,const Rank&best,const Candidate&b,U input,U leaving,bool&calibrated){
    const auto x=a.time(r,input,leaving), y=b.time(best,input,leaving);
    calibrated=x.measured && y.measured;
    if(!calibrated || x.us==y.us)return r.wins(best);
    return x.us<y.us;
}
// Diagnostic for explicitly paired synthetic sessions. Nothing from the prompt
// is emitted or persisted. Only one pending pair and at most 128 Ki tokens.
struct Comparison {size_t a=0,b=0,lcp=0;bool ready=false;};
struct Pair {
    std::mutex lock;
    std::string key;
    std::vector<int32_t> saved;
    U expiry=0;
    void clear(){
        std::fill(saved.begin(),saved.end(),0);saved.clear();key.clear();expiry=0;
    }
    template<class Headers,class Tokens> Comparison observe(const Headers&headers,const Tokens&t){
        std::string tag;
        for(const auto&h:headers){
            if(h.first.size()!=15 || h.second.size()!=32)continue;
            std::string k(h.first);
            for(auto&c:k)if(c>='A'&&c<='Z')c+='a'-'A';
            if(k=="x-ps5lm-compare")tag=h.second;
        }
        std::lock_guard<std::mutex> g(lock);
        if(now()>=expiry && expiry)clear();
        if(tag.empty()||tag.find_first_not_of("0123456789abcdef")!=std::string::npos||
           t.size()>131072 || !t.size())return {};
        if(tag!=key){
            clear();key=tag;expiry=now()+1800000000ULL;
            for(size_t i=0;i<t.size();i++)saved.push_back(int32_t(t[i]));
            return {};
        }
        size_t i=0;
        while(i<t.size() && i<saved.size() && saved[i]==int32_t(t[i]))++i;
        Comparison r{saved.size(),size_t(t.size()),i,true};clear();return r;
    }
};
inline Pair synthetic;
inline void reset(U fp){
    io.clear();prices.reset(fp);
    std::lock_guard<std::mutex> g(synthetic.lock);synthetic.clear();
}
}
