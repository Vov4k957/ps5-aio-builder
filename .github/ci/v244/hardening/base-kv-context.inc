    // On the scheduler thread only. No pointer to a slot crosses into HTTP
    // or the title thread. Ordinary work is gated until the final ready ack.
    bool base_idle(const sd2::BaseKV& k,const std::string& phase){
        auto& b=sd2::bus;
        sd2::Bus::Guard lock(b.mu);
        // Revalidate just before destructive release, even after writing the receipt.
        // Same-run abort can still recover the owned image through the exact ABI.
        if((phase=="kv_saving" || phase=="kv_releasing" || phase=="kv_checking") &&
           (!b.same_install6() || !b.portable6()))return false;
        if(phase=="kv_restoring" && b.run!=k.run && !b.portable6())return false;
        if(!b.ready || !b.enabled || (!b.mount6.empty() && !b.mounted6()) || b.phase!=phase || b.queued || b.inflight || b.saving ||
           b.step!="0" || b.owner!="-" || b.package!=k.package || b.boot!=k.boot ||
           b.base!=k.base || b.active!=k.base || b.run!=std::to_string(ps5lm13::stats().run) ||
           ps5lm13::stats().failed.load() || ps5lm13::stats().task.load()>=0 || quarantined13 ||
           sleeping || !ctx_tgt || !package22 || params_base.n_parallel!=1 || slots.size()!=1 ||
           !ltrial::trial.valid_list(params_base.lora_adapters))return false;
        auto& s=slots.front();
        return s.id==0 && !s.task && !s.is_processing() && s.pending13.empty() &&
               s.ctx_tgt==ctx_tgt && s.ctx_dft==ctx_dft && llama_get_memory(ctx_tgt) &&
               (!ctx_dft || llama_get_memory(ctx_dft));
    }
    bool base_positions(server_slot& s){
        const int64_t n=s.prompt.n_tokens();
        return n>0 && n<=s.n_ctx && llama_memory_seq_pos_max(llama_get_memory(ctx_tgt),s.id)==n-1 &&
            (!ctx_dft || (paired12()?draft_covers12(s.id,n):
                llama_memory_seq_pos_max(llama_get_memory(ctx_dft),s.id)==n-1));
    }
    bool base_owned(server_slot& s,const sd2::BaseKV& k){
        const auto g=s.slot_guard244();
        return k.owns(s.base_sid,g,sd2::bus.run) && g==s.base_guard &&
            s.view17.owner==ps5lm17::Role::chat && s.view17.chat==s.prompt.tokens.size() &&
            !s.prompt.tokens.has_media() && s.prompt.tokens.validate(ctx_tgt) &&
            ltrial::trial.same(params_base.lora_adapters,s.prompt.lora) && base_positions(s);
    }
    bool base_empty(server_slot& s,const std::string& expected){
        return sd2::BaseKV::dots(s.slot_guard244())==expected &&
            !s.task_prev && !s.view17.chat && s.prompt.tokens.empty() && s.prompt.checkpoints.empty() &&
            s.base_sid.empty() && llama_memory_seq_pos_max(llama_get_memory(ctx_tgt),s.id)<0 &&
            (!ctx_dft || llama_memory_seq_pos_max(llama_get_memory(ctx_dft),s.id)<0);
    }
    void clear_base(server_slot& s){
        ++s.slot_change244;
        s.prompt_clear();
        if(spec)common_speculative_clear_state(spec.get(),s.id);
        s.task_prev.reset();
        s.view17={};
        s.base_sid.clear();s.base_guard.clear();
    }
    bool save_base(server_slot& s,sd2::BaseKV& k,const sd2::KVFiles& files,
                   const std::string& abi,const std::string& packet){
        if(!base_owned(s,k) || !k.match_save(sd2::fields(packet)) || !sd2::bus.verify(packet) ||
           !files.directory(true))return false;
        if(disk_points11())prompt_cache->writer11.finish();
        const auto packed=s.prompt.tokens.serialize();
        const ps5lm_ssd::SlotWrite staged(files.path());
        if(packed.empty() || packed.size()%sizeof(llama_token) || !staged.reserve244())return false;
        size_t points=0,cp=0,dr=0;
        const size_t target=llama_state_seq_save_file(ctx_tgt,staged.temp.c_str(),s.id,
            reinterpret_cast<const llama_token*>(packed.data()),packed.size()/sizeof(llama_token));
        if(!target || !save_slot_checkpoints(staged.temp,s,cp,points,nullptr) ||
           points!=s.prompt.checkpoints.size() || (points && !cp) ||
           !save_slot_draft(staged.temp,s,dr,nullptr) || (ctx_dft && !dr) ||
           !staged.publish())return false;
        const auto bytes=target+cp+dr;
        k.info={{"complete",true},{"target_B",target},{"checkpoints_B",cp},{"draft_B",dr},
            {"points",points},{"bytes",bytes},{"tokens",s.prompt.tokens.size()},
            {"tokens_sha",sd2::bus.hash(std::string(packed.data(),packed.size()))}};
        k.image=files.read(files.path(),bytes,nullptr,true,&k.info);
        if(!sd2::hex(k.image,64) || !base_idle(k,"kv_saving") || !base_owned(s,k))return false;
        k.info.update(sd2::J{{"pair_id",sd2::bus.hash("pair1|"+k.id+"|"+abi+"|"+k.image)},
            {"abi",abi},{"requested",points},{"skipped",0},{"task",s.task_prev?s.task_prev->id:-1}});
        k.save=files.commit("save.json",{{"id",k.id},{"packet",packet},{"abi",abi},
            {"sha256",k.image},{"image",k.info}});
        return sd2::hex(k.save,64);
    }
    bool import_base(server_slot& s,sd2::BaseKV& k,const sd2::KVFiles& files){
        const auto path=files.path();
        const auto& i=k.info;
        size_t count=0;
        const auto expected=i.at("target_B").get<size_t>();
        if(!expected || !llama_state_seq_load_file(ctx_tgt,path.c_str(),s.id,nullptr,0,&count) ||
           !count || count>expected/sizeof(llama_token))return false;
        llama_tokens packed(count);
        if(llama_state_seq_load_file(ctx_tgt,path.c_str(),s.id,packed.data(),packed.size(),&count)!=expected ||
           count!=packed.size() || i.at("tokens_sha")!=sd2::bus.hash(std::string(
               reinterpret_cast<const char*>(packed.data()),count*sizeof(llama_token))))return false;
        auto restored=server_tokens::deserialize(packed,mctx!=nullptr);
        if(!restored.size() || restored.has_media() || !restored.validate(ctx_tgt) ||
           restored.size()>size_t(s.n_ctx) || restored.size()!=i.at("tokens"))return false;
        if(prompt_cache)prompt_cache->release_slot_lineage(s.id,true);
        s.prompt.clear();
        s.prompt.tokens=std::move(restored);
        Previous244 previous{};
        size_t declared=0,total=0;
        auto cp=load_slot_checkpoints(path,expected,s,declared,total,previous);
        if(cp!=i.at("checkpoints_B") || declared!=i.at("points") ||
           s.prompt.checkpoints.size()!=declared || total!=i.at("bytes"))return false;
        auto dr=load_slot_draft(path,expected+cp,s,true);
        if(dr!=i.at("draft_B") || (ctx_dft && !dr) || total!=expected+cp+dr ||
           !base_positions(s) || files.read(path,total)!=k.image)return false;
        s.prompt.lora=params_base.lora_adapters;
        s.view17.owner=ps5lm17::Role::chat;
        s.view17.chat=uint32_t(s.prompt.tokens.size());
        s.task_prev.reset();++s.slot_change244;
        s.base_sid=k.sid;s.base_guard=s.slot_guard244();
        k.restored_guard=sd2::BaseKV::dots(s.base_guard);
        k.restored_run=sd2::bus.run;
        k.loaded["loaded_tokens"]=s.prompt.tokens.size();
        k.loaded["target_pos"]=llama_memory_seq_pos_max(llama_get_memory(ctx_tgt),s.id);
        k.loaded["draft_pos"]=ctx_dft?sd2::J(llama_memory_seq_pos_max(llama_get_memory(ctx_dft),s.id)):sd2::J(nullptr);
        return s.view17.chat==i.at("tokens") && s.base_sid==k.sid &&
            ltrial::trial.same(params_base.lora_adapters,s.prompt.lora);
    }
    void service_base(){
        auto& b=sd2::bus;
        sd2::BaseKV k;
        std::string phase,packet,run;
        {
            sd2::Bus::Guard lock(b.mu);
            phase=b.phase;packet=b.kv_packet;k=b.kv;run=b.run;
        }
        bool imported=false,erasing=false;
        const auto perform=[&]()->bool{
            if(!k.valid() || !base_idle(k,phase))return false;
            auto& s=slots.front();
            const sd2::KVFiles files(k.id);
            // package22 must already exist. Never initiate a weight scan.
            const auto abi=std::to_string(sys_cache_fingerprint())+"."+std::to_string(s.n_ctx);
            if(phase=="kv_saving")return save_base(s,k,files,abi,packet);
            if(phase=="kv_checking"){
                return run==k.run && base_empty(s,k.empty) &&
                    files.receipt("empty.json",b.hash(k.confirmation().dump()))==k.confirmation() &&
                    files.receipt("release.json",k.release).is_object() &&
                    files.receipt("save.json",k.save).is_object();
            }
            if(phase=="kv_releasing"){
                if(!base_owned(s,k) || !k.match_control(sd2::fields(packet),"kv-release") ||
                   !b.verify(packet) || !files.verify(k,abi,false))return false;
                k.empty=run+".-1.0.0."+std::to_string(s.slot_change244+1);
                // Durable authorization before erase. A release is confirmed only
                // after the predicted empty guard AND both memories are observed.
                k.release=files.commit("release.json",{{"packet",packet},{"empty_guard",k.empty}});
                if(!sd2::hex(k.release,64) || !base_idle(k,phase) || !base_owned(s,k))return false;
                erasing=true;
                clear_base(s);
                if(!base_empty(s,k.empty))return false;
                if(!sd2::hex(files.commit("empty.json",k.confirmation()),64)){
                    k.error="release_receipt"; // restore from the pre-erase receipt
                    sd2::Bus::Guard lock(b.mu);
                    b.kv=k;b.schedule("kv_restoring");return false;
                }
                return true;
            }
            if(phase!="kv_restoring")return false;
            const auto guard=run==k.run?k.empty:run+".-1.0.0.0";
            if(!base_empty(s,guard) || !files.verify(k,abi,true) ||
               !base_idle(k,phase) || !base_empty(s,guard))return false;
            imported=true;
            return import_base(s,k,files) && base_idle(k,phase);
        };
        bool ok=false;
        try{ok=perform();}catch(...){ok=false;}
        if(!ok && imported)clear_base(slots.front()); // only our previously empty destination
        sd2::Bus::Guard lock(b.mu);
        if(phase=="kv_releasing" && b.phase=="kv_restoring")return;
        if(b.phase!=phase){b.hold();return;}
        b.kv_packet.clear();
        if(!ok){
            b.kv.error=phase+"_failed";
            if(phase=="kv_checking")b.finish(false);
            if(phase=="kv_saving" || (phase=="kv_releasing" && !erasing)){
                b.kv.result="denied";b.change("open");
            }else{
                if(erasing){k.error=b.kv.error;b.kv=k;}
                b.kv.result="hold";b.hold();
            }
            return;
        }
        auto& snapshot=slots.front();
        b.slot6={{"id",snapshot.id},{"guard",snapshot.slot_guard244()},
                 {"counts",{snapshot.prompt.tokens.size(),snapshot.view17.chat}}};
        b.kv=std::move(k);
        if(phase!="kv_restoring")b.kv.error.clear();
        if(phase=="kv_saving"){b.kv.result="saved";b.change("kv_saved");}
        else if(phase=="kv_releasing"){b.kv.result="released";b.change("kv_released");}
        else if(phase=="kv_checking")b.phase="kv_checked"; // same live signed challenge
        else{b.touched=true;b.kv.result="imported";b.change("kv_imported");}
    }
