#include "ps5lm-v22.h"
#include <cassert>
int main(){
    using namespace ps5lm22;
    Output o;o.start=248068;o.end=248069;o.valid=true;
    o.token(o.start);o.token(10);o.token(11);o.token(o.end);o.token(15);
    assert(o.marks==2 && o.thought==2 && o.other==1 && !o.in && o.closed);
    Output forced;forced.valid=true;forced.in=true;forced.end=o.end;
    for(int i=0;i<2048;i++)forced.token(i%8+1);
    assert(forced.repeating() && forced.thought==2048);
    forced.token(forced.end);assert(forced.thought==2048 && !forced.in);
    for(int n:{4,8,64,256})for(int accepted=0;accepted<=3;accepted++){
        std::vector<uint16_t> prev(n,0xfc00),cur(n);
        int before=0;
        for(int j:{0,1,2,3,accepted,accepted+1}){
            int now=(n-2+j)/2;
            mask(cur.data(),prev.data(),n,before,now,uint16_t(0),uint16_t(0xfc00));
            for(int i=0;i<n;i++)assert(cur[i]==(i<now?0:0xfc00));
            prev=cur;before=now;
        }
    }
    record(1,1,4,5,6,7,8,false);
    record(2,4,0,0,0,11,0,true,true);
    record(3,5,0,2,0,1,6,true);
    assert(totals[0].count==3 && totals[0].cached==4 && totals[0].evaluated==7 &&
           totals[0].out==6 && totals[0].cancel==2 && totals[0].held==1 && totals[0].slot==14);
    Moments m;float a[]={1,-2,3},b[]={3,4,-1},bad[]={0,NAN,0};
    assert(m.add(a,3) && m.add(b,3) && !m.add(bad,3));
    assert(m.n==2 && m.sum2[0]==10 && m.sum2[1]==20 && m.sum2[2]==10 && m.peak==4);
}
