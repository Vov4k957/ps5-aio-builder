// SPDX-License-Identifier: GPL-3.0-or-later
#include "profile11.hpp"
#include "screen_final.hpp"
#include "ps5lm-v23.h"
#include "ps5lm-bench2.h"
#include <cassert>
#include <set>
#include <cstdio>
#include "navigation.inc"
int main(){
    using namespace pool23;
    View v{};v.complete=v.valid=true;v.total=12480*MiB;v.free=384*MiB;v.largest=128*MiB;
    assert(!screen_final::can_open(v,60*MiB,false,false));
    v.free=480*MiB;
    assert(screen_final::can_open(v,60*MiB,false,false));
    assert(!screen_final::can_open(v,60*MiB,true,false));
    assert(!screen_final::can_open(v,5*MiB,false,false));
    v.largest=16*MiB;
    assert(!screen_final::can_open(v,60*MiB,false,false));
    v.complete=false;assert(!screen_final::can_open(v,60*MiB,false,true));
    for(unsigned mask=0;mask<(1u<<nGroups2);mask++){
        auto c=view2(0,mask);
        std::set<int> ids;
        assert(c.count>=9 && c.count<=nCatalog2);
        for(int i=0;i<c.count;i++){
            int start=first11(0,i,mask);
            assert(i>=start && i<start+page11);
            auto r=c.rows[i];
            if(!r.header){
                assert(expanded2(mask,r.group) && ids.insert(int(r.id)).second);
                if(cfgIndex11(r.id)>=0)assert(cfgIndex11(r.id)<profile11::count);
            }
            int cursor=i;unsigned next=mask;
            if(up2(c,cursor,next)){
                assert(cursor>=0 && cursor<view2(0,next).count);
                assert(view2(0,next).rows[cursor].header);
            }
            if(r.header){
                auto t=view2(0,mask^(1u<<r.group));
                assert(t.count>i && t.rows[i].group==r.group && t.rows[i].header);
            }
        }
        if(mask==4095)assert(ids.size()==69);
        if(!mask)assert(ids.empty() && c.count==9);
    }
    using namespace bench2;
    using H=std::map<std::string,std::string>;
    auto b=parse(H{{"X-PS5LM-QBench","abcdef0123456789:180000"}},100);
    assert(b.nonce==0xabcdef0123456789ULL && b.deadline==180000100);
    assert(!parse(H{{"X-PS5LM-QBench","abcdef0123456789:360001"}},0).nonce);
    begin(2,b,true);assert(!due(1,b.deadline) && !due(2,1) && due(2,b.deadline-100));
    end(2);assert(!due(2,b.deadline));
    begin(3,parse(H{{"x-ps5lm-qbench","abcdef0123456789:trace"}},0),true);
    struct Token{int id;float logit;};
    Token logits[]={{1,2.2f},{3,4.3f},{2,4.2f}};
    struct A{Token *data;size_t size;};
    probe(A{logits,3},2);
    assert(live.samples==1 && logits[0].id==1);
    end(3);
    std::printf("4096 menu masks, %d rows, request=%zu\n",nCatalog2,sizeof(ps5lm23::Request));
}
