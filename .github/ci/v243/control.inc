struct Control {
    std::string run,owner="-",step="0",nonce,next,reason="ok";
    U stamp=0,deadline=0,duration=0;
    bool eligible_boot=false,enabled=false,ready=false;
    const uint8_t *key=public_key15;
    bool active()const{return step!="0";}
    static bool clean(const Profile&p){
        return p.has_confirmed&&!p.trial&&!p.recovered&&p.active==p.selected&&
          profile11::valid_menu(p.confirmed)&&profile11::valid_ui24(p.saved_ui24)&&
          profile11::valid_ui24(p.live_ui24);
    }
    void boot(Profile&p,U start,U now,bool local,bool package,int argc,char **argv){
        run=std::to_string(start);
        eligible_boot=local;
        enabled=local&&clean(p)&&p.active==p.confirmed;
        if(!enabled||!package||argc<=0||!argv)return;
        for(int i=0;i<argc&&i<4;i++){
            if(!argv[i]||std::strncmp(argv[i],"S24|",4))continue;
            Packet q;
            if(parse(argv[i],p.confirmed,p.saved_ui24,now,q,key)&&q.op=='t'&&q.run!=run){
                owner=q.owner;step=q.step;
                p.active=p.selected=q.values;p.live_ui24=q.ui;p.temporary15=true;
                duration=q.seconds*second;deadline=now+duration;
            }
            return;
        }
    }
    void confirmed(const Profile &p,U now){
        enabled=eligible_boot&&clean(p);
        ready=enabled;
        if(active())deadline=now+std::min(duration,~U(0)-now);
    }
    void cancel(){next.clear();nonce.clear();}
    bool reject(const char *why){reason=why;return false;}
    void clear_trial(){owner="-";step="0";deadline=duration=0;}
    bool accept(const std::string&wire,Profile &p,U now,bool idle){
        Packet q;
        if(!enabled||!idle||!ready||!clean(p)||nonce.empty())return reject("busy");
        if(!parse(wire,p.confirmed,p.saved_ui24,now,q,key))return reject("invalid_or_expired");
        if(q.nonce!=nonce||q.stamp!=stamp||q.run!=run)return reject("stale");
        if(active()&&q.owner!=owner)return reject("owner");
        nonce.clear();reason="ok";
        if(q.op=='b'){
            if(!active())return reject("no_trial");
            next.clear();return true;
        }
        if(q.op=='t'){
            U n=0;
            if(!number(step,n)||q.index!=n+1)return reject("step");
            next=wire;return true;
        }
        if(!active()||!p.temporary15||step!=q.step||q.values!=p.active||q.ui!=p.live_ui24)
            return reject("profile");
        if(q.op=='r'){duration=q.seconds*second;deadline=now+duration;return false;}
        // Promotion is a separate signed command after observing this exact Ready.
        // No process restart and no unsigned pending state.
        if(!p.promote24())return reject("save");
        clear_trial();return false;
    }
    bool poll(Profile &p,U now,bool idle,bool failed,bool freeToRestart){
        next.clear();
        if(active()&&(now>=deadline||failed)){
            nonce.clear();return freeToRestart;
        }
        if(!enabled||!idle){nonce.clear();return false;}
        const auto root=p.root+"/sweep15.";
        const auto wire=take(root+"cmd");
        if(!wire.empty()){
            const bool reload=accept(wire,p,now,idle&&freeToRestart);
            nonce.clear();
            if(reload)return true;
        }
        const auto ask=take(root+"ask");
        if(hex(ask,32)){
            nonce.clear();
            const bool eligible=idle&&ready&&clean(p)&&freeToRestart;
            const auto body="R24|"+ask+"|"+std::to_string(now)+"|"+run+"|"+
                full24(p.confirmed,p.saved_ui24)+"|"+full24(p.active,p.live_ui24)+"|"+owner+"|"+step+"|"+
                (eligible?"ready":"busy")+"|"+reason+"|"+std::to_string(deadline)+"\n";
            if(reply(root+"status",body)&&eligible){nonce=ask;stamp=now;reason="ok";}
        }
        return false;
    }
};
}
