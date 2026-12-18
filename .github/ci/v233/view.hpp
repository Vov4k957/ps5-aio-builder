// A short lived, session-bound copy. HTTP threads must never touch a slot,
// the scheduler, the disk cache or a mutable price table.
#pragma once
#include "ps5lm-policy232.h"
namespace view233 {
using U=policy232::U;
template<class Headers> std::string key(const Headers&headers){
    for(const auto&h:headers){
        if(h.second.size()!=32 || h.first.size()!=12)continue;
        std::string k(h.first),v(h.second);
        for(auto&c:k)if(c>='A'&&c<='Z')c+='a'-'A';
        if(k=="x-ps5lm-view" && v.find_first_not_of("0123456789abcdef")==std::string::npos)return v;
    }
    return {};
}
struct Point {U n,bytes;};
struct Quote {U epoch=0,lcp=0,past=0;double cost=-1,per=-1;};
struct Snapshot {
    std::string owner;
    std::vector<int32_t> tokens;
    std::vector<Point> points;
    policy232::Prices prices;
    U epoch=0,expires=0;
    template<class Tokens> Quote probe(const std::string&who,const Tokens&input)const{
        if(who.empty()||owner!=who||!epoch||!prices.profile||policy232::now()>=expires||
           !input.size()||prices.limited!=policy232::io.limit.load())return {};
        Quote out{epoch};
        while(out.lcp<tokens.size() && out.lcp<input.size() && tokens[out.lcp]==input[out.lcp])++out.lcp;
        out.per=prices.rates[policy232::prefill].cost(1);
        if(out.lcp==tokens.size() && out.lcp<input.size())out.past=out.lcp;
        U bytes=0;
        for(const auto&p:points)if(p.n<=out.lcp && p.n<input.size() && p.n>out.past && p.bytes){
            out.past=p.n;bytes=p.bytes;
        }
        if(out.past){
            const auto t=prices.estimate(policy232::live,input.size(),out.past,0,bytes,
                out.past==tokens.size()?0:tokens.size());
            if(t.measured)out.cost=t.us;
        }
        return out;
    }
};
struct Store{
    std::mutex mutex;
    Snapshot previous;
    U epoch=0;
    void clear(){std::lock_guard<std::mutex> g(mutex);previous={};}
    void publish(Snapshot s){
        std::lock_guard<std::mutex> g(mutex);
        s.epoch=++epoch;s.expires=policy232::now()+600000000;
        previous=std::move(s);
    }
    template<class Tokens> Quote read(const std::string&who,const Tokens&input){
        std::lock_guard<std::mutex> g(mutex);
        if(previous.epoch && policy232::now()>=previous.expires)previous={};
        return previous.probe(who,input);
    }
};
inline Store store;
}
