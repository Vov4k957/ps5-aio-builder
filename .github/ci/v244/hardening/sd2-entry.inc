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
// This second kernel cell survives both temporary Vision runs. A disk
// image, a profile match, or replayed chat history cannot arm it.
void collect_base2(){
    auto& b=sd2::bus;
    sd1::Store st;
    if(!b.enabled)return;
    if(!st.open_store(false,true)){
        if(st.fd>=0 || errno!=ENOENT)b.hold();
        return;
    }
    if(st.available())return;
    b.kv_pending=true;
    if(!b.kv.unpack(st.inspect_base()) || b.kv.boot!=st.boot || b.kv.package!=b.package ||
       b.kv.run==b.run){
        b.kv.error="reservation";b.hold();return;
    }
    b.boot=st.boot;b.kv.result="away";b.change("kv_wait");
}
bool prepare_base2(const Profile& p){
    auto& b=sd2::bus;
    auto& k=b.kv;
    if(!b.kv_pending)return true;
    sd1::Store st;
    if(!st.open_store(false,true) || st.boot!=k.boot || st.inspect_base()!=k.seal() ||
       b.base!=k.base || b.package!=k.package || !clear2(p) || !sd1::saved(p) ||
       p.active244!=p.confirmed244 || p.live_ui24!=p.saved_ui24)return false;
    if(active()){
        // Never import BASE KV into the K1 preview or its SD2 return.
        return step=="1" && k.mode=="k1" && k.owner==owner && b.active==k.vision &&
            p.temporary15 && sd1::vision(p,p.active);
    }
    return !p.temporary15 && !sd.locked() && owner=="-" && b.active==k.base;
}
bool arm_base2(const std::string& packet,const std::string& vision){
    auto& b=sd2::bus;
    auto& k=b.kv;
    if(!b.portable6() || b.phase!="kv_checked" || b.kv_pending || k.result!="released" ||
       k.run!=run || k.package!=b.package || k.epoch!=b.epoch || k.base!=b.base ||
       !hex(k.release,64) || !hex(k.save,64) || !hex(b.kv_salt,32) ||
       b.nonce!=b.hash("BK1|"+k.release+"|"+b.kv_salt).substr(0,32))return false;
    sd1::Store st;
    if(!st.open_store(true,true) || !st.available() || st.boot!=k.boot || !b.live(sd2::now()))return false;
    k.vision=vision;k.enter=b.hash(packet);k.challenge=b.nonce;
    if(!st.reserve(k.seal())){
        k.error="arm";b.hold();return false;
    }
    b.kv_pending=true;k.result="away";
    if(!b.live(sd2::now())){b.handoff_failed();return false;}
    return true;
}
bool base_ready2(const Profile& p){
    auto& b=sd2::bus;
    return enabled && ready && !active() && !p.temporary15 && !sd.locked() && !deadline &&
        b.owner=="-" && b.step=="0" && clean(p) && clear2(p) &&
        b.run==run && b.active==b.base && b.package==sd.package &&
        b.base==full24(p.confirmed,p.saved_ui24,p.confirmed244) &&
        b.active==full24(p.active,p.live_ui24,p.active244) && sd1::saved(p);
}
bool control_base2(const Profile& p,const std::string& packet){
    auto& b=sd2::bus;
    if(!base_ready2(p) || !b.mounted6() || b.kv_pending || !b.live(sd2::now()))return false;
    auto f=sd2::fields(packet);
    if((b.action=="kv-save" || b.action=="kv-release") &&
       (!b.same_install6() || !b.portable6()))return false;
    if(b.action=="kv-save"){
        if(b.phase!="open" || !b.touched || f.size()!=15)return false;
        sd2::BaseKV k;
        k.id=sd1::fresh();k.sid=f[9];k.owner=f[12];k.mode=f[13];k.guard=f[11];
        k.run=run;k.base=b.base;k.boot=b.boot;k.package=b.package;k.epoch=b.epoch;
        if(!k.valid() || !k.match_save(f))return false;
        k.result="saving";b.kv=k;b.schedule("kv_saving",packet);
        return true;
    }
    if(!b.kv.match_control(f,b.action) || b.kv.run!=run || b.kv.epoch!=b.epoch)return false;
    if(b.phase=="kv_saved" && b.action=="kv-release"){
        b.schedule("kv_releasing",packet);return true;
    }
    if(b.action!="kv-abort")return false;
    if(b.phase=="kv_saved"){
        b.kv.result="aborted";b.change("open");return true;
    }
    if(b.phase!="kv_released")return false;
    b.schedule("kv_restoring");
    return true;
}
// The kernel reservation is never reconstructed from a file on disk.
std::string returned_record6;
void collect_menu6(){
    auto& b=sd2::bus;
    if(!b.enabled || b.phase=="recovery_hold")return;
    sd1::Store st;
    if(!st.open_store(false,false,true)){
        if(st.fd>=0 || errno!=ENOENT)b.hold();
        return;
    }
    if(st.available())return;
    returned_record6=st.inspect_base();
    if(!b.visit6.parse(sd2::fields(returned_record6),true,b.hash) ||
       b.visit6.boot!=st.boot || b.visit6.identity!=b.package || b.visit6.source==run ||
       (b.kv_pending && (b.visit6.owner!=b.kv.owner || b.visit6.base!=b.kv.base))){
        b.hold();return;
    }
    b.boot=st.boot;
    if(!b.kv_pending)b.change("visit_wait");
}
bool publish_menu6(const std::string& arg){
    auto& b=sd2::bus;
    auto f=sd2::fields(arg);
    if(f.size()!=8 || f[0]!="DX1" || !b.mounted6() || b.package6.at("descriptor_sha256")!=f[3] ||
       !hex(f[1],32) || !b.window(sd2::now()))return false;
    sd1::Store st;
    if(!st.open_store(true,false,true) || st.boot!=b.boot || !st.available())return false;
    const bool edit=f[5]!="-";
    menu6::Visit v;
    v.argv_hash=b.hash(arg);v.visit=f[1];v.source=b.run;v.identity=b.package;v.descriptor=f[3];
    v.boot=b.boot;v.epoch=b.epoch;v.base=b.base;v.active=b.active;v.edit=f[5];
    v.binding=edit?b.binding:"-";v.ticket=edit?b.ticket:"-";
    v.owner=edit?b.owner:b.kv_pending?b.kv.owner:"-";
    v.id=edit?b.hash(v.visit+"|"+v.edit):"-";
    auto data=v.wire();
    if(!v.parse(sd2::fields(data),false,b.hash) || !st.reserve(data))return false;
    return true;
}
void failed_menu6(const std::string& arg){
    sd1::Store st;
    if(st.open_store(false,false,true)){
        auto data=st.inspect_base();
        if(data.rfind("MV1|"+sd2::bus.hash(arg)+"|",0)==0 && sd2::fields(data).size()==15)st.burn();
    }
}
bool return_menu6(){
    auto& b=sd2::bus;
    if(returned_record6.empty())return b.phase!="boot_locked";
    auto& v=b.visit6;
    if(!b.mounted6() || !v.attach(b.package6) || v.base!=b.base || v.boot!=b.boot ||
       v.identity!=b.package || v.run==run)return false;
    if(active()){
        if(b.phase!="boot_locked" || v.owner!=owner || v.ticket!=b.ticket || v.binding!=b.binding ||
           v.active!=b.active || v.source!=b.source || v.edit=="-")return false;
    }else if(b.active!=b.base || owner!="-")return false;
    b.returned6=true;
    if(v.sha!="-"){
        b.retained6=b.retained_file6();
        if(!b.retained6)return false;
    }
    if(active())return true;
    sd1::Store st;
    return st.open_store(false,false,true) && st.boot==v.boot &&
        st.inspect_base()==returned_record6 && st.burn()==returned_record6;
}
void setup2(){
    auto &b=sd2::bus;
    b.fresh=sd1::fresh;b.hash=ltrial::hash;
    b.verify=[](const std::string& w){
        return sd2::grammar(w) && sd1::signed_exact(w,w.substr(0,w.size()-129),link_owner_key);
    };
    b.run=run;b.package=sd.package;b.epoch=sd1::fresh();
    b.enabled=hex(sd.package,128) && hex(b.epoch,32);
    collect_base2();
    collect_menu6();
}
bool resume2(Profile&p,U start){
    using std::string;
    auto& b=sd2::bus;
    auto f=sd2::fields(sd2_record);
    sd1::Store st;
    // salt, ctx, moe, signed ARM. Recheck the signature, both profiles,
    // the boot, package, source, live clock, and original lease after burn.
    if(b.phase=="recovery_hold" || !b.enabled || !st.open_store(false) || f.size()!=18 || !hex(f[0],32) ||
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
    if(b.phase=="recovery_hold")return;
    b.clean6=clean(p) && clear2(p);
    b.profile6={{"schema","ps5lm-profile-v1"},{"run",run},{"epoch",b.epoch},{"owner",owner},{"step",step},
        {"base_hash",b.base},{"active_hash",b.active},{"tap_receipt",nullptr},
        {"doc",{{"menu",p.confirmed},{"active",p.active},{"ui",p.saved_ui24},{"live_ui",p.live_ui24},
                {"weights",p.confirmed244},{"active_weights",p.active244}}}};
    if(!return_menu6()){b.hold();return;}
    if(!prepare_base2(p)){b.kv.error="return_profile";b.hold();return;}
    if(b.phase=="boot_locked"){
        b.ready=true;b.change("ready_locked",60000000);
    }else if(!sd.locked()){
        b.storage=[]()->std::string{
            sd1::Store store;
            if(!store.open_store(true) || !store.sync_root() || !store.available())return {};
            return store.boot;
        };
        b.ready=true;
        if(b.kv_pending && !active())b.change("kv_wait");
        else b.change("open");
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
    if(b.phase.rfind("kv_",0)==0){
        if(b.phase=="kv_wait" || b.phase=="kv_imported"){
            if(failed){b.kv.error="base_failed";b.hold();return false;}
            if(!idle || !quiet || !ready || !b.ready)return false;
            if(!base_ready2(p) || b.kv.base!=b.base || b.kv.boot!=b.boot ||
               b.kv.package!=b.package){b.kv.error="base_mismatch";b.hold();return false;}
            if(b.phase=="kv_wait"){
                sd1::Store st;
                if(!b.kv_pending || !st.open_store(false,true) || st.boot!=b.boot ||
                   st.inspect_base()!=b.kv.seal() || st.burn()!=b.kv.seal()){
                    b.kv.error="spent";b.hold();return false;
                }
                b.kv_pending=false;
                b.schedule("kv_restoring");
            }else{
                if(b.kv.restored_run!=run || b.kv.restored_guard.empty()){
                    b.kv.error="import";b.hold();return false;
                }
                b.kv.result="restored";b.change("open");
            }
            return false;
        }
        if(b.phase!="kv_saved" && b.phase!="kv_released" && b.phase!="kv_checked")return false;
        if(failed){b.kv.error="base_failed";b.hold();return false;}
        if(b.wire.empty())return false;
    }
    if(expire && (b.phase!="open" || b.kv_pending)){
        if(!b.wire.empty())b.finish(false);
        if(b.phase=="running" || b.phase=="reserved" || b.phase=="save_pending")b.hold();
        if(b.phase=="recovery_hold" || !quiet)return false;
        b.change("rolling_back");return true;
    }
    if(b.wire.empty())return false;
    const auto packet=b.wire;
    bool ok=enabled && ready && idle && quiet && !failed && clean(p) && clear2(p) &&
        (nonce.empty() || (now>stamp && now-stamp>challenge)) &&
        (b.mount6.empty() || b.mounted6()) && b.verify(packet) && b.owner==owner && b.deadline==deadline && b.step==step &&
        b.base==full24(p.confirmed,p.saved_ui24,p.confirmed244) &&
        b.active==full24(p.active,p.live_ui24,p.active244) &&
        b.live(sd2::now());
    if(ok && (b.action=="web" || b.action=="klein"))ok=b.same_install6();
    auto owner_hex=[]{
        std::string out;
        for(auto byte:link_owner_key){
            out+="0123456789abcdef"[byte>>4];out+="0123456789abcdef"[byte&15];
        }
        return out;
    };
    bool reload=false;
    if(ok && b.phase=="kv_released" && (b.action=="web" || b.action=="preview")){
        // Preserve wire, nonce and timestamp for title-thread validation
        // after the scheduler has rechecked the empty guard.
        b.phase="kv_checking";b.kv_work.store(true);return false;
    }
    const bool used=b.phase=="kv_checked";
    const bool pristine=b.phase=="open" && !b.touched && !b.kv_pending;
    if(ok && b.action.rfind("kv-",0)==0)ok=control_base2(p,packet);
    else if(ok && b.action=="arm")ok=arm2(p,packet);
    else if(ok && b.action=="web"){
        // No temporary profile, return intent, K1 ownership or chat slot may be borrowed.
        const auto f=sd2::fields(packet);
        sd1::Store store;
        ok=(pristine || (used && b.kv.mode=="web")) && f.size()==13 && f[1]=="sd-web-v1" && !active() &&
           b.step=="0" && b.owner=="-" && b.active==b.base && !p.temporary15 &&
           !sd.locked() && sd1::saved(p) && store.open_store(true) && store.sync_root() &&
           store.available() && store.boot==f[11] && clear2(p) && b.mounted6() &&
           b.package6.at("descriptor_sha256")==f[10] && b.live(sd2::now());
        if(ok && used)ok=arm_base2(packet,"-");
        if(ok){
            b.deadline=sd2::Bus::end_at(sd2::now(),60000000);
            b.editor_stamp=f[10];
            b.editor_args="DX1|"+f[8]+"|"+f[9]+"|"+f[10]+"|"+owner_hex()+"|-|-|"+std::to_string(b.deadline);
            b.change("editor_pending");
        }
    }
    else if(ok && b.action=="klein"){
        const auto f=sd2::fields(packet);
        ok=b.phase=="armed" && f.size()==14 && f[1]=="sd-klein-v3" && f[6]==sd.armed &&
           f[7]==b.binding && p.temporary15 && sd1::saved(p) && b.mounted6() &&
           b.package6.at("descriptor_sha256")==f[11] &&
           sd1::vision(p,p.active) && b.live(sd2::now());
        if(ok){
            b.editor_stamp=f[11];
            b.editor_args="DX1|"+f[8]+"|"+f[12]+"|"+f[11]+"|"+owner_hex()+"|"+f[9]+"|"+f[10]+"|"+f[5];
            b.change("editor_pending");
        }
    }
    else if(ok && b.action=="confirm"){
        ok=b.phase=="ready_locked" && sd.matches(p) && sd1::saved(p) && b.mounted6() &&
           b.retained6 && b.retained_file6();
        if(!ok){b.retained6=false;b.hold();}
        if(ok){
            const auto v=sd2::fields(packet);
            const auto proof=digest({{"#sd-ready-v3",packet.substr(0,packet.size()-129)}});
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
            ok=(pristine || (used && b.kv.mode=="k1" && q.owner==b.kv.owner && sd1::saved(p))) &&
               q.op=='t' && q.index==1 && !active() && !p.temporary15 && !sd.locked() &&
               q.ui==p.live_ui24 && q.weights==p.confirmed244 && sd1::vision(p,q.values);
        }else ok=ok && b.action=="restore" && q.op=='b' && active() && q.owner==owner &&
                 sd.matches(p) && sd1::saved(p);
        ok=ok && b.live(sd2::now());
        if(ok && used && b.action=="preview")
            ok=arm_base2(packet,full24(q.values,q.ui,q.weights));
        if(ok && b.action=="preview")next=packet;
        if(ok){reload=true;b.change("rolling_back");}
    }
    if(ok)nonce.clear();
    b.finish(ok);
    if(!ok && b.phase=="kv_checked")b.change("kv_released");
    if(!ok && quiet && b.phase!="open" && !b.window(sd2::now())){
        b.change("rolling_back");return true;
    }
    return reload;
}
