// SPDX-License-Identifier: MIT
#include "ps5lm-v13.h"
#include "ps5lm-v19.hpp"
#include <cassert>
#include <initializer_list>
struct Point {
    int64_t n_tokens=0;
    bool pinned=false;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11;
};
using Points=std::list<std::shared_ptr<const Point>>;
static auto point(int n,bool user=false,bool pinned=false) {
    auto p=std::make_shared<Point>();
    p->n_tokens=n;p->pinned=pinned;
    p->ssd11=std::make_shared<ps5lm_ssd::Ticket>();
    p->ssd11->state=1;p->ssd11->turn20=user;
    return p;
}
static bool has(const Points &p,int n) {
    return std::any_of(p.begin(),p.end(),[&](const auto &v){return v->n_tokens==n;});
}
int main() {
    using namespace ps5lm_ssd;
    auto edge=[](int64_t n){return n==45521;};
    assert(before_user20(45516,45961,edge));
    assert(!before_user20(45522,45961,edge));
    assert(!before_user20(45504,45961,edge));
    assert(!before_user20(45516,45521,edge));
    struct Span { int pos,len,role; };
    std::vector<Span> spans={{0,10380,1},{10380,35137,2},{45521,12,3}};
    auto where=ps5lm20::locate(spans,45521);
    assert(where.index==2 && where.role==3 && !where.offset);
    assert(ps5lm20::locate(spans,45520).index==-1);
    assert(ps5lm20::locate(spans,-1).index==-1);
    for (bool user:{false,true}) {
        Points p;
        for(int i=1;i<=13;i++) p.push_back(point(3000*i,false,i==1));
        p.push_back(point(42320));p.push_back(point(45516,user));
        p.push_back(point(45956));p.push_back(point(48644));
        trim(p,16,49764,48644);
        assert(p.size()==16 && has(p,3000) && has(p,48644));
        assert(has(p,45516)==user);
        int past=0;
        for(const auto &q:p) if(q->n_tokens<=45521) past=q->n_tokens;
        assert(45521-past==(user?5:3201));
    }
    for (int cap:{2,3,7,8,16}) {
        Points p;
        for(int i=1;i<=40;i++) {
            p.push_back(point(i*100,true,i==1));
            trim(p,cap,i*100,(i-1)*100);
            assert(p.size()<=size_t(cap) && has(p,i*100));
            if(cap>=8 && i>=4) assert(has(p,100)&&has(p,(i-2)*100)&&has(p,(i-3)*100));
        }
        auto bad=point(4100,true);bad->ssd11->state=-1;
        p.push_back(bad);trim(p,cap,4100);
        assert(!has(p,4100));
    }
}
