#include "ps5lm-block2.h"
#include <cassert>
int main(){
    using namespace b2310;
    Verify24 v;
    for(U n=1;n<=8;n++){
        for(U a=0;a<=n;a++){
            Boundary24 cut(n,a+1);
            assert(cut.kept==a&&cut.rejected==n-a);
            v.accept(n,a+1,cut.rejected,v.prev_verify+5,v.prev_writes+8);
            v.state(n+1,n+1,8);
        }
        auto &b=v.by[n];
        assert(b.full==1&&b.kept+b.rejected==(n+1)*(n+1));
        assert(b.tail==n*(n+1)*8&&b.verify==5*(n+1)&&b.writes==8*(n+1));
    }
    assert(!v.invalid);
    v.accept(3,3,2,1000,1000);
    assert(v.invalid==1);
    v.inject(true,5,11,true);v.inject(false,2,3,true);v.inject(true,4,0,false);
    assert(v.device_rows==5&&v.host_us==3&&v.errors==1);
}
