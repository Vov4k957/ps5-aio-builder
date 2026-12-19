// SPDX-License-Identifier: GPL-3.0-or-later
#include "sweep15.hpp"
#include <cassert>
#include <fstream>
#include <filesystem>
#include <iostream>

using namespace sweep15;
static std::string readall(const char *file){
    std::ifstream s(file);
    return {std::istreambuf_iterator<char>(s),{}};
}
int main(){
    std::filesystem::create_directory("profile");
    Profile p;
    p.open("profile");
    p.active["-c"]="98304";
    p.active["-ub"]="256";
    p.active["--moe-cache-mib"]="7680";
    p.active["-ctk"]="q8_0";p.active["-ctv"]="q4_0";
    p.active["-fa"]="on";p.active["-b"]="auto";
    p.selected=p.active;
    const auto base=p.active;
    assert(profile11::valid_menu(base) && p.commit());
    const auto state=readall("profile/menu-state.json");
    assert(!state.empty());
    uint8_t seed[32]={4},sk[64],pk[32];
    crypto_ed25519_key_pair(sk,pk,seed);
    std::string nonce(32,'1'),owner(32,'2');
    Control c;c.key=pk;
    c.boot(p,90,90,true,false,0,nullptr);
    auto sign=[&](Control &a,std::string changes,std::string step="1",std::string session=""){
        std::string b="S15|"+a.run+"|"+nonce+"|"+std::to_string(a.stamp)+"|"+digest(base)+"|"+
            (session.empty()?owner:session)+"|"+step+"|"+changes;
        uint8_t sig[64];
        crypto_ed25519_sign(sig,sk,reinterpret_cast<const uint8_t*>(b.data()),b.size());
        b+='|';
        for(auto byte:sig){char s[3];std::snprintf(s,sizeof s,"%02x",byte);b+=s;}
        return b;
    };
    auto ask=[&](Control &a,U t){
        std::ofstream("profile/sweep15.ask")<<nonce<<"\n";
        assert(!a.poll(p,t,true,false,true));
        assert(a.stamp==t && a.nonce==nonce);
        assert(readall("profile/sweep15.status").ends_with("|ready\n"));
    };
    assert(!c.ready && c.enabled);
    c.confirmed(p,95);
    ask(c,100);
    auto cmd=sign(c,"-c=16384,-ub=128");
    Packet q;
    assert(!parse(cmd,base,101,q)); // different key
    assert(!c.accept(cmd,p,101,false));
    assert(!c.accept(cmd,p,99,true));
    assert(!c.accept(cmd,p,101+challenge,true));
    assert(!c.accept(cmd.substr(1),p,101,true));
    auto altered=cmd;altered.at(cmd.find("128"))='2';
    assert(!c.accept(altered,p,101,true));
    for(auto invalid:{"-c=1","--port=8081","-c=16384,-c=32768","-ub=64,-c=16384","-fa=off",
         "-np=2","-c=262144","-b=256,-c=16384,-ub=512","PS5LM_HEADLESS=off","-c=16384,","--moe-cache-mib=8192"})
        assert(!c.accept(sign(c,invalid),p,101,true));
    for(auto step:{"0","2","01","257"})assert(!c.accept(sign(c,"-",step),p,101,true));
    auto pending=p;pending.selected["-c"]="16384";
    assert(!c.accept(cmd,pending,101,true));
    pending=p;pending.confirmed["-ub"]="64";
    assert(!c.accept(cmd,pending,101,true));
    std::ofstream("profile/sweep15.cmd")<<cmd<<"\n";
    assert(c.poll(p,102,true,false,true) && c.next==cmd);
    assert(!c.accept(cmd,p,103,true));
    c.cancel();assert(c.next.empty());
    char *args[]={cmd.data(),nullptr};
    Control trial;trial.key=pk;
    trial.boot(p,140,151,true,true,1,args);
    assert(trial.step=="1" && trial.owner==owner && p.temporary15);
    assert(p.active.at("-c")=="16384" && p.active.at("-ub")=="128");
    assert(p.commit() && !p.stage(p.page()) && p.confirmed==base);
    trial.confirmed(p,170);
    assert(readall("profile/menu-state.json")==state);
    Profile cold;cold.open("profile");
    assert(!cold.temporary15 && cold.active==base);
    Control drop;drop.key=pk;
    drop.boot(cold,141,151,true,false,1,args);
    assert(!drop.active() && cold.active==base);
    drop.boot(cold,142,151+challenge,true,true,1,args);
    assert(!drop.active() && cold.active==base);
    ask(trial,190);
    assert(!trial.accept(cmd,p,192,true));
    assert(!trial.accept(sign(trial,"-","0",std::string(32,'3')),p,192,true));
    assert(!trial.accept(sign(trial,"-c=16384","1"),p,192,true));
    auto next=sign(trial,"-c=16384","2");
    assert(trial.accept(next,p,192,true));
    assert(trial.next==next);
    Control second_trial;second_trial.key=pk;
    args[0]=next.data();
    second_trial.boot(cold,202,210,true,true,1,args);
    assert(second_trial.active() && cold.active.at("-ub")==base.at("-ub") && cold.confirmed==base);
    assert(!second_trial.poll(cold,214,false,true,false));
    assert(second_trial.poll(cold,215,false,true,true) && second_trial.next.empty());
    assert(!trial.poll(p,171+lease,false,false,false));
    assert(trial.poll(p,172+lease,true,false,true) && trial.next.empty());
    trial.confirmed(p,173+lease);
    ask(trial,175+lease);
    assert(trial.accept(sign(trial,"-","0"),p,176+lease,true) && trial.next.empty());
    p.open("profile");
    assert(!p.temporary15 && p.active==base && p.selected==base && readall("profile/menu-state.json")==state);
    std::ofstream("profile/sweep15.cmd")<<std::string(1800,'x');
    assert(take("profile/sweep15.cmd").empty());
    std::ofstream("profile/sweep15.cmd")<<cmd;
    assert(take("profile/sweep15.cmd").empty());
    std::cout<<"profile digest "<<digest(base)<<std::endl;
}
