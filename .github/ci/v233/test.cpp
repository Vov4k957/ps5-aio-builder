#include "ps5lm-view233.hpp"
#include <map>
#include <cassert>
int main(){
 using namespace view233;
 std::map<std::string,std::string> h{{"X-PS5LM-View",std::string(32,'a')}};
 Snapshot x;
 x.owner=key(h);assert(x.owner.size()==32);
 x.tokens={1,2,3,4,5};x.points={{2,51},{3,40}};
 x.prices.reset(99);
 std::vector<int32_t> in={1,2,3,4,6,7};
 store.publish(x);
 auto a=store.read(x.owner,in);
 assert(a.past==3&&a.lcp==4&&a.cost<0&&a.epoch);
 for(int i=0;i<3;i++){
    x.prices.note(policy232::prefill,100,200);
    x.prices.note(policy232::rollback,40,300);
    x.prices.note(policy232::park,5,200);
 }
 store.publish(x);
 auto b=store.read(x.owner,in);
 assert(b.epoch!=a.epoch&&b.cost==506);
 assert(store.read("other",in).epoch==0);
 assert(store.read(x.owner,x.tokens).past==3);
 in[4]=5;
 assert(store.read(x.owner,in).cost==2);
 policy232::io.limit=true;assert(!store.read(x.owner,in).epoch);
 policy232::io.limit=false;
 store.clear();assert(!store.read(x.owner,in).epoch);
}
