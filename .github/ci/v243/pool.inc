// Allocation-free. Keep both exact sets private, never log or persist an address.
using Span24=std::pair<Bytes,Bytes>;
struct Record24 {
    Span24 spans[512];
    unsigned n=0;
    bool add(Bytes at,Bytes len){
        if(n==512)return false;
        spans[n++]={at,len};return true;
    }
};
template<class Query> View sample(int64_t total,Query query,unsigned budget=512){
    using Clock=std::chrono::steady_clock;
    const auto us=[](auto t){return std::chrono::duration_cast<std::chrono::microseconds>(t.time_since_epoch()).count();};
    Record24 first,second;
    const auto t=Clock::now();
    auto a=walk(total,query,budget,&first);
    const auto m=Clock::now();
    a.first_us=us(m)-us(t);
    if(!a.complete)return a;
    auto b=walk(total,query,budget,&second);
    b.first_us=a.first_us;b.second_us=us(Clock::now())-us(m);
    b.probes+=a.probes;b.before=a.free;b.before_largest=a.largest;b.before_ranges=a.ranges;
    if(!b.complete)return b;
    auto equal=[&](){return first.n==second.n&&std::equal(first.spans,first.spans+first.n,second.spans);};
    b.diff=(a.free!=b.free?1:0)|(a.largest!=b.largest?2:0)|(first.n!=second.n?4:0);
    if(!equal()){
        std::sort(first.spans,first.spans+first.n);
        std::sort(second.spans,second.spans+second.n);
        if(equal())b.reordered=true;
        else b.diff|=8;
    }
    if(b.diff){b.complete=false;b.error=-4;}
    return b;
}
