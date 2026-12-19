#include "sweep15.hpp"
#include "pool23.hpp"
#include "settings.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
using namespace sweep15;
static std::string encode(const Map&m,const Map&ui){
    std::string out;
    for(auto &[key,choices]:profile11::choices24()){
        const auto &v=(key.front()=='@'?ui:m).at(key);
        std::istringstream parser(choices);std::string value;
        unsigned n=0;
        while(parser>>value&&value!=v)++n;
        assert(value==v&&n<256);
        char part[4];snprintf(part,sizeof part,"%02x",n);out+=part;
    }
    return out;
}
int main(int argc,char**argv){
    if(argc==2){
        std::ofstream out(argv[1]);
        for(auto &[k,v]:profile11::choices24())out<<k<<"\t"<<v<<"\n";
        return out?0:1;
    }
    for(int k=0;k<4;++k){
        using namespace pool23;
        int pass=0;
        auto v=sample(6*unit,[&](int64_t lo,int64_t hi,int64_t*p,size_t*n){
            if(lo==0 && hi==6*unit)++pass;
            int first=(k==2&&pass==2)?1:0,second=4;
            if(k==1&&pass==2)std::swap(first,second);
            *n=0;
            for(int site:{first,second}){
                if(k==3&&pass==2&&site==second)continue;
                if(int64_t(site*unit)>=lo&&int64_t((site+1)*unit)<=hi){*p=site*unit;*n=unit;break;}
            }
            return 0;
        });
        assert(v.complete==(k<=1)&&v.reordered==(k==1));
        assert(k<2?!v.diff:v.error==-4&&(v.diff&8));
        if(k==2)assert(v.diff==8);
        if(k==3)assert(v.diff&1);
    }
    std::filesystem::create_directory("profile");
    auto ui=profile11::ui24(true,true,false,2,false);
    Profile p;p.open("profile");p.live_ui24=p.saved_ui24=ui;assert(p.commit());
    auto base=p.active;
    assert(profile11::choices24().size()==70);
    auto a=base;
    for(auto k:profile11::joint24)a.at(k)="auto";
    const auto plan=profile11::resolve24(a);
    assert(plan.why.size()==10&&profile11::valid_menu(a));
    assert(plan.live.at("--spec-draft-n-max")=="3"&&plan.live.at("PS5LM_QSA2")=="8");
    auto custom=a;custom.at("-ctv")="f16";custom.at("PS5LM_CACHE236")="tail32";
    assert(profile11::resolve24(custom).live.at("PS5LM_PREFILL2")=="base");
    assert(profile11::resolve24(custom).live.at("PS5LM_CACHE236")=="tail32");
    for(auto &arg:profile11::server_args(plan.live,"/data/PS5LM"))assert(arg!="--checkpoint-min-step=auto");
    uint8_t seed[32]={4},sk[64],pk[32];crypto_ed25519_key_pair(sk,pk,seed);
    Control c;c.key=pk;c.boot(p,90,90,true,false,0,nullptr);c.confirmed(p,95);
    auto ask=[&](Control &a,U t){
        std::ofstream("profile/sweep15.ask")<<std::string(32,'1')<<"\n";
        assert(!a.poll(p,t,true,false,true)&&a.stamp==t);
    };
    auto sign=[&](Control &v,std::string data,std::string step="1",char who='2'){
        std::string b="S24|"+v.run+"|"+v.nonce+"|"+std::to_string(v.stamp)+"|"+full24(base,ui)+"|"+std::string(32,who)+"|"+step+"|"+data;
        uint8_t sig[64];crypto_ed25519_sign(sig,sk,reinterpret_cast<const uint8_t*>(b.data()),b.size());
        b+='|';
        for(auto byte:sig){char s[3];snprintf(s,sizeof s,"%02x",byte);b+=s;}
        return b;
    };
    ask(c,100);
    Packet q;
    for(auto &[key,opts]:profile11::choices24()){
        std::istringstream stream(opts);std::string val;
        while(stream>>val){
            auto m=base,u=ui;
            (key.front()=='@'?u:m)[key]=val;
            auto msg=sign(c,"t120."+encode(m,u));
            bool ok=parse(msg,base,ui,101,q,pk);
            assert(ok==profile11::valid_menu(m));
            if(ok)assert(q.values==m&&q.ui==u);
        }
    }
    auto u=profile11::ui24(false,false,true,5,true);
    a["-ub"]="512";a["--moe-cache-mib"]="8192";a["--port"]="8090";a["-b"]="512";
    auto packed=encode(a,u);
    auto msg=sign(c,"t120."+packed);
    assert(!parse(msg,base,ui,101,q)&&!parse(msg,base,u,101,q,pk));
    assert(!parse(msg,base,ui,101+challenge,q,pk));
    assert(!c.accept(msg,p,101,false));
    assert(c.accept(msg,p,101,true)&&!c.accept(msg,p,101,true));
    char *args[]={msg.data()};
    Control t;t.key=pk;t.boot(p,150,151,true,true,1,args);
    assert(p.temporary15&&p.commit()&&p.active==a&&p.live_ui24==u);t.confirmed(p,160);
    Profile cold;cold.open("profile");assert(cold.active==base&&cold.live_ui24==ui);
    ask(t,165);
    assert(!t.accept(sign(t,"r200."+packed,"1",'3'),p,166,true));
    assert(!t.accept(sign(t,"r200."+packed),p,166,true)&&t.deadline==166+200*second);
    auto fail=t;assert(!fail.poll(p,fail.deadline,false,false,false));
    assert(fail.poll(p,fail.deadline,true,false,true)&&fail.next.empty());
    assert(fail.poll(p,170,false,true,true));
    ask(t,171);
    auto restore=t;
    assert(restore.accept(sign(t,"b0.-","0"),p,172,true)&&restore.next.empty());
    assert(!t.accept(sign(t,"c0."+encode(base,ui)),p,172,true)&&p.temporary15);
    ask(t,174);assert(!t.accept(sign(t,"c0."+packed),p,175,true));
    assert(!t.active()&&!p.temporary15);
    cold.open("profile");assert(cold.active==a&&cold.live_ui24==u);
    std::cout<<"24.3 pool, 70 fields, auto, lease, stale/foreign, rollback and promotion OK\n";
}
