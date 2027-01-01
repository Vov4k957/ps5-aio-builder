// Inside link_settings::Interface. Only this title thread changes profile state.
std::string sd2_record;
void collect2(){
    sd1::Store store;
    if(store.open_store(false))sd2_record=store.burn();
}
bool clear2(const Profile&p){
    for(auto leaf:{"/link-settings.ask","/link-settings.cmd","/link-sd1.go","/link-sd1.confirm",
                   "/model.txt","/text-only"})
        if(!sd1::absent(p.root+leaf))return false;
    return sd1::absent(sd1::intent_path(p.root));
}
void setup2(){
    auto &b=sd2::bus;
    b.fresh=sd1::fresh;b.hash=ltrial::hash;
    b.verify=[](const std::string& w){
        return sd2::grammar(w) && sd1::signed_exact(w,w.substr(0,w.size()-129),link_owner_key);
    };
    b.run=run;b.package=sd.package;b.epoch=sd1::fresh();
    b.enabled=hex(sd.package,128) && hex(b.epoch,32);
}
bool resume2(Profile&p,U start){
    using std::string;
    auto& b=sd2::bus;
    auto f=sd2::fields(sd2_record);
    sd1::Store st;
    // salt, ctx, moe, signed ARM. Recheck the signature, both profiles,
    // the boot, package, source, live clock, and original lease after burn.
    if(!b.enabled || !st.open_store(false) || f.size()!=18 || !hex(f[0],32) ||
       f[3]!="L01" || f[4]!="sd-arm-v2" || !hex(f[6],32) || !hex(f[8],32) ||
       f[9]!="1" || !hex(f[13],64) || f[14]!=st.boot || f[15]!=sd.package || !hex(f[16],32) ||
       !b.verify(sd2_record.substr(f[0].size()+f[1].size()+f[2].size()+3)) ||
       !clear2(p) || p.temporary15 || !sd1::saved(p) ||
       p.live_ui24!=p.saved_ui24 || f[11]!=full24(p.confirmed,p.saved_ui24,p.confirmed244))return false;
    U a=0,issued=0,end=0;
    if(!number(f[5],a) || !a || !number(f[7],issued) || a>issued || issued>=start ||
       !number(f[10],end) || end<=sd2::now() || end-issued>3600*second)return false;
    auto m=p.confirmed;
    m.at("-c")=f[1];m.at("--moe-cache-mib")=f[2];m.at("--mmproj")="on";
    if(!sd1::vision(p,m) || f[12]!=full24(m,p.saved_ui24,p.confirmed244))return false;
    b.source=f[5];b.binding=f[13];b.ticket=digest({{"#sd-intent-v2",sd2_record}});
    b.owner=owner=f[8];b.step=step="1";b.deadline=deadline=end;b.boot=st.boot;
    b.base=f[11];b.active=sd.target=f[12];
    sd.ready_proof="pending";sd.challenged=true;
    p.active=p.selected=m;p.temporary15=true;
    b.change("boot_locked");
    return true;
}
void ready2(const Profile&p){
    auto &b=sd2::bus;sd2::Bus::Guard lock(b.mu);
    if(!b.enabled || !ready || !enabled)return;
    b.base=full24(p.confirmed,p.saved_ui24,p.confirmed244);
    b.active=full24(p.active,p.live_ui24,p.active244);
    b.owner=owner;b.step=step;b.deadline=deadline;
    if(b.phase=="boot_locked"){
        b.ready=true;b.change("ready_locked",60000000);
    }else if(!sd.locked()){
        b.storage=[]()->std::string{
            sd1::Store store;
            if(!store.open_store(true) || !store.sync_root() || !store.available())return {};
            return store.boot;
        };
        b.ready=true;b.change("open");
    }
}
bool arm2(Profile&p,const std::string& packet){
    auto &b=sd2::bus;
    const auto f=sd2::fields(packet);
    sd1::Store store;
    if(sd.locked() || !p.temporary15 || step!="1" || !hex(owner,32) ||
       p.active244!=p.confirmed244 || p.live_ui24!=p.saved_ui24 ||
       !sd1::vision(p,p.active) || !store.open_store(false) || f.size()!=15 ||
       f[11]!=store.boot || f[12]!=sd.package || f[13]!=b.epoch || !sd1::saved(p))return false;
    const auto salt=sd1::fresh();
    auto data=salt+"|"+p.active.at("-c")+"|"+p.active.at("--moe-cache-mib")+"|"+packet;
    if(salt.empty() || !clear2(p) || !b.live(sd2::now()) || !store.reserve(data))return false;
    b.ticket=sd.armed=digest({{"#sd-intent-v2",data}});
    b.source=run;b.binding=f[10];b.change("armed");
    return true;
}
// The caller holds b.mu. A control consumes the sole outstanding challenge,
// including a denied attempt. A regular dashboard request wins conflicts.
bool poll2(Profile&p,U now,bool idle,bool failed,bool freeToRestart){
    auto& b=sd2::bus;
    // The caller's timestamp predates acquisition of b.mu.
    now=sd2::now();
    bool quiet=freeToRestart && !b.queued && !b.saving && !b.inflight && ps5lm13::stats().task.load()<0;
    bool expire=failed || (deadline && now>=deadline) || !b.window(now);
    if(b.phase=="rolling_back" || b.phase=="recovery_hold")return false;
    if(expire && b.phase!="open"){
        if(!b.wire.empty())b.finish(false);
        if(b.phase=="running" || b.phase=="reserved" || b.phase=="save_pending")b.hold();
        if(b.phase=="recovery_hold" || !quiet)return false;
        b.change("rolling_back");return true;
    }
    if(b.wire.empty())return false;
    const auto packet=b.wire;
    bool ok=enabled && ready && idle && quiet && !failed && clean(p) && clear2(p) &&
        (nonce.empty() || (now>stamp && now-stamp>challenge)) &&
        b.verify(packet) && b.owner==owner && b.deadline==deadline && b.step==step &&
        b.base==full24(p.confirmed,p.saved_ui24,p.confirmed244) &&
        b.active==full24(p.active,p.live_ui24,p.active244) &&
        b.live(sd2::now());
    bool reload=false;
    if(ok && b.action=="arm")ok=arm2(p,packet);
    else if(ok && b.action=="confirm"){
        ok=b.phase=="ready_locked" && sd.matches(p) && sd1::saved(p);
        if(ok){
            const auto v=sd2::fields(packet);
            const auto proof=digest({{"#sd-ready-v2",packet.substr(0,packet.size()-129)}});
            const auto t=sd2::now();
            ok=b.live(t) && sd2::Bus::end_at(t,90000000);
            if(ok){
                b.png=v[4];b.receipt=v[5];
                b.proof=sd.ready_proof=proof;
                b.change_at("confirmed",90000000,t);
            }
        }
    }else if(ok){
        Packet q;
        ok=parse(packet,p.confirmed,p.saved_ui24,p.confirmed244,now,q,key) &&
           q.run==run && q.nonce==b.nonce && q.stamp==b.stamp;
        if(ok && b.action=="preview"){
            ok=q.op=='t' && q.index==1 && !active() && !p.temporary15 && !sd.locked() &&
               q.ui==p.live_ui24 && q.weights==p.confirmed244 && sd1::vision(p,q.values);
        }else ok=ok && b.action=="restore" && q.op=='b' && active() && q.owner==owner &&
                 sd.matches(p) && sd1::saved(p);
        ok=ok && b.live(sd2::now());
        if(ok && b.action=="preview")next=packet;
        if(ok){reload=true;b.change("rolling_back");}
    }
    if(ok)nonce.clear();
    b.finish(ok);
    if(!ok && quiet && b.phase!="open" && !b.window(sd2::now())){
        b.change("rolling_back");return true;
    }
    return reload;
}
