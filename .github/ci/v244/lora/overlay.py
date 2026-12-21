"""PKG-only module discovery, signed S24 and target-only mixtures."""
from pathlib import Path
here=Path(__file__).resolve().parent
def sub(s,old,new):
    if s.count(old)!=1:raise ValueError((old[:76],s.count(old)))
    return s.replace(old,new)
def include(s):return '#include "ps5lm-lora1.hpp"\n'+s

def sweep(s):
    s=include(s)
    s=sub(s,'full24(Map m,const Map &ui){','''full24(Map m,const Map &ui,const std::string &weights){
    m.emplace("#catalog",ltrial::catalog);
    m.emplace("#weights",weights);''')
    s=sub(s,'    char op=0;', '    char op=0; std::string weights;')
    s=sub(s,'const Map &ui,U now,Packet &out','const Map &ui,const std::string &original,U now,Packet &out')
    s=sub(s,'full24(base,ui)','full24(base,ui,original)')
    s=sub(s,'    Map m,u;',(here/'ticket.inc').read_text().rstrip())
    s=sub(s,'!profile11::valid_menu(m)||','!profile11::valid_menu(m)||!ltrial::compatible(weights,m)||')
    s=sub(s,'std::move(m),std::move(u),op};','std::move(m),std::move(u),op,weights};')
    s=sub(s,'p.active==p.selected&&','p.active==p.selected&&p.active244==p.selected244&&')
    s=sub(s,'enabled=local&&clean(p)&&p.active==p.confirmed;', 'enabled=local&&clean(p)&&p.active==p.confirmed&&p.active244==p.confirmed244;')
    s=s.replace('p.confirmed,p.saved_ui24,now,q,key','p.confirmed,p.saved_ui24,p.confirmed244,now,q,key')
    s=sub(s,'p.active=p.selected=q.values;', 'p.active244=p.selected244=q.weights;p.active=p.selected=q.values;')
    s=sub(s,'q.ui!=p.live_ui24)', 'q.ui!=p.live_ui24||q.weights!=p.active244)')
    s=sub(s,'full24(p.confirmed,p.saved_ui24)','full24(p.confirmed,p.saved_ui24,p.confirmed244)')
    return sub(s,'full24(p.active,p.live_ui24)','full24(p.active,p.live_ui24,p.active244)')

def package(s):
    s=sub(s,'namespace package10 {',(here/'check.inc').read_text().replace('#include "weights.inc"',(here/'weights.inc').read_text())+'\nnamespace package10 {')
    a=s.index('        // Drafts are never candidates')
    b=s.index('        if (m.pkg_kind == "mmproj"',a)
    s=s[:a]+'''        if(m.pkg_kind=="adapter"||m.pkg_kind=="lora"){
            ltrial::inventory.add(path,m,false);
            continue;
        }
        if(m.arch=="dflash"||m.arch=="dflash2"||m.arch=="dspine2"){
            ltrial::inventory.add(path,m,true);
            pkg.drafts.push_back(path);
            continue;
        }
'''+s[b:]
    s=sub(s,'pkg.drafts.size()!=1','ltrial::draft(ltrial::selected).empty()')
    return sub(s,'pkg.drafts.front()','ltrial::draft(ltrial::selected)')

def app(s):
    start='    auto initial18=package10::discover(sandbox_path("/app0/models"));'
    s=sub(s,start,'')
    s=sub(s,'    profile11::Profile profile;','''    ltrial::inventory.begin(sandbox_path("/app0/models"),data_root(),profile11::full_read244(data_root()));
'''+start+'''
    if(ltrial::inventory.overflow)notify("PS5LM · В PKG больше 256 дополнительных модулей");
    ltrial::inventory.complete(initial18.error.empty()&&initial18.model.arch=="qwen4exp"&&initial18.model.n_embd==2048);
    profile11::Profile profile;''')
    s=sub(s,'    const auto plan24=profile11::resolve24(profile.active);','''    if(!menu2313 && local_screen && !ltrial::bind(profile.active244,profile.active.at("--spec-type")=="draft-dflash2",
                     data_root(),sweep.active()?sweep.owner+"-"+sweep.run:std::string{},
                     profile.active.at("PS5LM_FILE_CHECK")!="Быстрый")){
        notify("PS5LM · Не удалось открыть профиль модулей");
        return 1;
    }
    ltrial::selected=profile.active244;
    ps5lm13::log("modules244 count=%zu catalog=%s active=%s",ltrial::modules.size(),
                  ltrial::catalog.c_str(),profile.active244.c_str());
    const auto plan24=profile11::resolve24(profile.active);''')
    s=sub(s,'models.pkg.drafts.size()!=1','ltrial::draft(dash.settings().config11.weights244).empty()')
    s=sub(s,'pkg.drafts.size()!=1','ltrial::draft(profile.active244).empty()')
    s=s.replace('put one Qwen4 35B DFlash2 GGUF in the package models folder.', 'выберите совместимый черновик из PKG.')
    s=s.replace('profile.selected!=profile.active','(profile.selected!=profile.active||profile.selected244!=profile.active244)')
    s=sub(s,'const profile11::Page boot11{plan24.live,{}};', 'const profile11::Page boot11{plan24.live,{},profile.active244};')
    a='screen_final::memory_message(text,m,status,warn);'
    return sub(s,a,a+r'''
        if(local_screen && headless && std::strcmp(status,"Генерация ответа")==0){
            const size_t used=std::strlen(text);
            const double rate=ltrial::speed.rate(ps5lm13::stats().task.load(),ps5lm13::us());
            std::snprintf(text+used,sizeof text-used,"\nСкорость — %.1f ток/с",rate);
        }''')

def capture(s):
    # Patch the 0112 paired target only. Other models retain their upstream path.
    key='''    const bool mix = variant == LLAMA_DFLASH_VARIANT_DFLASH2 &&
                     llama_model_is_qwen4_35b_a3b(&ctx->get_model());'''
    return sub(include(s),key,'''    const bool paired244 = variant == LLAMA_DFLASH_VARIANT_DFLASH2 &&
                     llama_model_is_qwen4_35b_a3b(&ctx->get_model());
    const bool mix = paired244 && !ltrial::trial.mean;
    if(paired244)ltrial::capture(lid,mix);''')

def graph(s):
    return sub(include(s),'if (!(flags & TENSOR_SKIP) && enable_merge) {\n            layer.ffn_gate_up_shexp',
        'if (!(flags & TENSOR_SKIP) && enable_merge && !ltrial::split()) {\n            layer.ffn_gate_up_shexp')
def experts(s):
    # Match the conservative path used for real LoRAs on both trial controls as well.
    return sub(include(s),'arch==LLM_ARCH_QWEN4EXP && loras->empty() && !weight_before_ffn',
        'arch==LLM_ARCH_QWEN4EXP && !ltrial::trial.test && loras->empty() && !weight_before_ffn')
def server(s):
    s=include(s)
    s=sub(s,'slot.output22={};','slot.output22={};ltrial::speed.reset(task.id);')
    s=sub(s,'slot.output22.token(result.tok);','''slot.output22.token(result.tok);
        ltrial::speed.token(slot.task->id,ps5lm13::us());''')
    s=sub(s,'params_base = params;', '''params_base = params;
        ltrial::captured_mix.store(0);
        ltrial::captured_mean.store(0);
        if(ltrial::trial.test){
            if(is_resume || !ltrial::trial.prepare(params_base))return false;
            view233::store.clear();
        }''')
    s=sub(s,'llama_init = common_init_from_params(params_base);','''llama_init = common_init_from_params(params_base);
        if(ltrial::trial.test && (!llama_init || !ltrial::trial.valid_list(params_base.lora_adapters)))return false;''')
    a='common_params params_dft = common_base_params_to_speculative(params_base);'
    s=sub(s,a,a+'''
                params_dft.lora_adapters.clear();''')
    a='SRV_TRC("%s", "speculative decoding context initialized\\n");'
    s=sub(s,a,a+'''
            if(!ltrial::trial.draft_sha.empty()){
                const auto &d=ltrial::trial;
                const auto mix=ltrial::captured_mix.load(),mean=ltrial::captured_mean.load();
                ps5lm13::log("tap244 sha=%s mode=%s source=%s origin=%s causal_meta=%s mix_mask=%u mean_mask=%u",
                    d.draft_sha.c_str(),d.tap_mode.c_str(),d.mean?"hc_mean":"attn_mix",
                    d.origin.c_str(),d.causal.c_str(),unsigned(mix),unsigned(mean));
                // Five configured layer inputs. Reject partial or cross-wired capture.
                if((mix||mean)&&(d.mean?(mix||mean!=31):(mean||mix!=31)))return false;
            }''')
    a='identity22(&early2312);'
    s=sub(s,a,'''if(ltrial::trial.test){
            if(!ctx_tgt || (params_base.speculative.has_dft() && (!ctx_dft ||
               llama_model_dflash_variant(llama_get_model(ctx_dft))!=LLAMA_DFLASH_VARIANT_DFLASH2)))return false;
            ps5lm13::log("mix244 active=%s target=%zu draft_lora=0 split=%d pairs=%d",
                    ltrial::selected.c_str(),params_base.lora_adapters.size(),int(ltrial::split()),ltrial::trial.pairs);
        }
        '''+a+'if(ltrial::trial.test && !package22)return false;')
    # Keep package content validation independent of the trial, then bind persistent and live fingerprints.
    a='h.update(&draft232,sizeof draft232);'
    s=sub(s,a,a+'''
        if(ltrial::trial.test){
            if(!ok)return 0;
            h.update(ltrial::trial.id.data(),ltrial::trial.id.size());
        }''')
    s=sub(s,'get_task_lora(task).empty() && slot.lora.empty() && task.params.cache_prompt',
       '''ltrial::trial.same(get_task_lora(task),slot.lora) &&
            (!ltrial::trial.test || (task.params.lora.empty() && ltrial::trial.same(slot.lora,slot.prompt.lora))) &&
            task.params.cache_prompt''')
    s=sub(s,'task->params.cache_prompt && lora.empty() &&',
       '''task->params.cache_prompt && (ltrial::trial.test ?
                          (task->params.lora.empty() && ltrial::trial.same(lora,prompt.lora)) : lora.empty()) &&''')
    # Give trials their own generation range, below the JS safe-integer limit.
    a='policy232::reset(ok?package22:0);'
    s=sub(s,a,a+'if(ltrial::trial.test)view233::store.rebase1(package22);')
    s=sub(s,'auto task_loras = get_task_lora(task);','''if(ltrial::trial.test && !task.params.lora.empty()){
            send_error(task,"trial profile locked",ERROR_TYPE_INVALID_REQUEST);return false;
        }
        auto task_loras = get_task_lora(task);''')
    a='this->post_lora_adapters = [this](const server_http_req & req) {\n        auto res = create_response();'
    s=sub(s,a,a+'''
        if(ltrial::trial.test){
            res->error(format_error_response("trial profile locked",ERROR_TYPE_INVALID_REQUEST));
            return res;
        }''')
    # HTTP slot endpoints keep their own copy of params. Restrict explicit save/restore as well.
    a='params.slot_save_path + filename'
    if a not in s:raise ValueError('review explicit slot paths')
    s=s.replace(a,'(ltrial::trial.test ? ltrial::trial.root+"/slots/" : params.slot_save_path) + filename')
    s=sub(s,'if(!key.id)return;', 'if(!key.id || ltrial::trial.test)return;')
    return s
def view(s):
    a='    void clear(){std::lock_guard<std::mutex> g(mutex);previous={};}'
    return sub(s,a,a+'''
    void rebase1(U profile){
        std::lock_guard<std::mutex> g(mutex);previous={};
        epoch=((profile&0xffffffffULL)+1)<<20;
    }''')

def dash_header(s):
    return sub(s,'int   setting_row_ = 0;', '''int   setting_row_ = 0;
    bool mix244_=false, fine244_=false, enabled244_=false;
    int module244_=0;
    std::string preview244_;''')

def dashboard(s):
    s=include(s)
    s=s.replace('const bool dialog = market_confirm_', 'const bool dialog = mix244_ || market_confirm_')
    a='void Dashboard::update_settings(const hui::InputFrame & input, ui::Feedback & feedback) {'
    s=sub(s,a,a+'''
    if(mix244_){
        if(input.is_pressed(Action::back)){
            mix244_=false;feedback.play(Cue::back);return;
        }
        if(input.is_pressed(Action::north)){
            fine244_=!fine244_;feedback.play(Cue::toggle);return;
        }
        walk(input,module244_,int(ltrial::modules.size())+2,feedback);
        const bool ok=input.is_pressed(Action::confirm);
        const int delta=input.nav==Direction::left?-1:input.nav==Direction::right?1:0;
        if(!ok&&!delta)return;
        if(module244_==0){
            if(!ok)return;
            auto next=settings_.config11;
            const std::string mode=enabled244_?"draft-dflash2":"none";
            if(next.value("--spec-type")!=mode)next.apply("--spec-type",mode);
            next.weights244=preview244_;
            mix244_=false;
            if(next!=settings_.config11){
                settings_.config11=next;
                request_={Request::settings,""};
            }
            feedback.play(Cue::select);return;
        }
        if(module244_==1){
            if(ok){enabled244_=false;feedback.play(Cue::toggle);}
            return;
        }
        const size_t index=size_t(module244_-2);
        const auto &m=ltrial::modules[index];
        if(!m.reason.empty()){feedback.play(Cue::error);return;}
        if(m.draft){
            if(!ok)return;
            for(size_t i=0;i<ltrial::modules.size();++i)
                if(ltrial::modules[i].draft)ltrial::set(preview244_,i,int(i==index));
            enabled244_=true;
        }else{
            const int n=ltrial::get(preview244_,index);
            const int pct=ok?(n?0:100):std::clamp(n+delta*(fine244_?1:5),0,100);
            ltrial::set(preview244_,index,pct);
        }
        feedback.play(Cue::toggle);return;
    }''')
    a='    // Cross does what the row is: clears, flips a switch, or opens its choices.'
    s=sub(s,a,'''    if(setting_category_==0 && cfgIndex11(id)==key2("--spec-type")){
        preview244_=settings_.config11.weights244;
        if(!ltrial::valid(preview244_))preview244_=ltrial::defaults;
        enabled244_=settings_.config11.value("--spec-type")=="draft-dflash2";
        mix244_=true;module244_=0;fine244_=false;
        feedback.play(Cue::select);return;
    }
'''+a)
    a='void Dashboard::draw_settings(gfx::DrawList & l) const {'
    s=sub(s,a,a+'''
    if(mix244_){
        const ui::Fonts &f=fonts_;
        const int count=int(ltrial::modules.size())+2;
        const int first=std::clamp(module244_-3,0,std::max(0,count-page11));
        put(l,f.semibold,"DFlash2, DSpine2 и LoRA",kLeft,kTitleY,44,kInk);
        put(l,f.regular,"X   Выбор     Влево / вправо   Доля LoRA     Треугольник   Шаг "+
            std::string(fine244_?"1%":"5%")+"     O   Отмена",kLeft,kListY-30,22,kInk2);
        put(l,f.regular,std::to_string(module244_+1)+" / "+std::to_string(count),
            kRight-28,kListY-30,22,kInk2,gfx::Align::right);
        for(int i=first;i<std::min(count,first+page11);++i){
            const float y=kListY+float(i-first)*kRowPitch;
            if(i==module244_)l.rounded_rect({kLeft-18,y,kRight-kLeft+18,kRowH},14,kRaised);
            std::string title,note,value;
            if(i==0){
                title="Сохранить выбор";note="Применится при следующей загрузке модели";
                if(ltrial::modules.empty())note="В models нет распознанных модулей";
            }else if(i==1){
                title="Без черновика";note="Сохраняет выбранные LoRA";value=enabled244_?"":"Выбрано";
            }else{
                const auto &m=ltrial::modules[i-2];
                const auto n=ltrial::get(preview244_,i-2);
                title=std::string(m.spine?"DSpine2    ":m.draft?"DFlash2    ":"LoRA    ")+m.label;
                const auto file=m.path.substr(m.path.find_last_of('/')+1);
                note=m.sha.substr(0,12)+"    "+std::to_string((m.bytes+1023)/1024)+" КиБ    "+file;
                if(m.draft)note=std::string(n>1?"S24 ":"Авто ")+ltrial::source(m,n?n:1)+"    "+note;
                if(!m.reason.empty())value="Недоступно · "+m.reason;
                else if(m.draft)value=enabled244_&&n?"Выбрано":"";
                else value=n?std::to_string(n)+" %":"Выкл.";
            }
            put(l,f.semibold,f.semibold.font->fit(title,26,kRight-kLeft-420),kLeft+10,y+35,26,
                i==module244_?kBlue:kInk);
            put(l,f.regular,f.regular.font->fit(note,20,kRight-kLeft-410),kLeft+10,y+66,20,kInk2);
            put(l,f.regular,value,kRight-28,y+48,23,kBlue,gfx::Align::right);
        }
        return;
    }''')
    a='auto value=menu_text_final(key,value11(settings_,ix));'
    return sub(s,a,a+'''
            if(key=="--spec-type"&&ltrial::valid(settings_.config11.weights244)){
                int n=0;
                for(size_t j=0;j<ltrial::modules.size();++j)
                    if(!ltrial::modules[j].draft&&ltrial::get(settings_.config11.weights244,j))++n;
                if(settings_.config11.value("--spec-type")=="draft-dflash2")
                    for(size_t j=0;j<ltrial::modules.size();++j)
                        if(ltrial::modules[j].spine&&ltrial::get(settings_.config11.weights244,j))value="DSpine2";
                value+="   LoRA "+std::to_string(n);
            }''')

def client(folder):
    path=folder/'sweep.py'
    s=path.read_text()
    s=sub(s,'def values(d):',(here/'client.inc').read_text()+'\ndef values(d):')
    s=sub(s,'    encode(m)\n    return m','''    rows=inventory244(d)
    require(d['weights244']==d['running244'] and len(d['weights244'])==1+2*len(rows),'pending modules')
    m.update({'#catalog':d['catalog244'],'#weights':d['weights244']})
    encode(m)
    return m''')
    s=sub(s,'def encode(m):','''def encode(m):
    m=dict(m)
    require(re.fullmatch('[0-9a-f]{64}',m.pop('#catalog','')) and
            re.fullmatch('[0-3](?:[0-9a-f]{2}){0,256}',m.pop('#weights','')),'module fields missing')''')
    s=sub(s,"get(f,'menu-snapshot.json')","get(f,'menu-snapshot.json',262144)")
    s=sub(s,"else encode(m))","else encode(m)+'.W'+m['#weights'])")
    s=sub(s,"full({**rec['base'],**rows[rec['done']-1]})","full(target244(rec['base'],rows[rec['done']-1],doc))")
    s=sub(s,"for patch in rows:encode({**rec['base'],**patch})","for patch in rows:target244(rec['base'],patch,doc)")
    s=sub(s,"target={**rec['base'],**rows[i]}","target=target244(rec['base'],rows[i],doc)")
    s=sub(s,'            require(stats[\'free_mib\']>extra+a.reserve', '''            delta=weight_bytes244(target,doc)-weight_bytes244(values(doc),doc)
            extra+=max(0,(delta+1048575)//1048576)
            require(stats['free_mib']>extra+a.reserve''')
    s=sub(s,'stats,_=evidence(log,s.run,s.step,restoring=recovery)', '''stats,events244=evidence(log,s.run,s.step,restoring=recovery)
            stats['tap_log244']=[line for line in events244 if line.startswith(('tap244 ','dsp244 sha='))]''')
    s=sub(s,'            s,d,result,before=row','''            s,d,result,before=row
            tap_info244=confirm_tap244(d,result)''')
    s=sub(s,"            rec['results'].append(result)",'''            result['tap244']=tap_info244
            rec['results'].append(result)''')
    s=sub(s,"    require(not a.save or len(rows)==1,'use one explicit profile to save')",
        '''    require(not a.save or len(rows)==1,'use one explicit profile to save')
    if a.save:
        require(target244(rec['base'],rows[0],doc)['#weights'][0]<'2','a mismatched tap is temporary only')''')
    s=s.replace('returned 70/70','returned 70/70 + PKG modules')
    path.write_text(s)

def identity(s):
    # V23.16 already streams a new draft while reusing every verified
    # non-draft member. Permit the same for one draft replacing another.
    a='    auto draft=[](const Row&r){return r.role==3;};'
    return sub(s,a,a+'''
    if(now.size()==old.size() && std::count_if(now.begin(),now.end(),draft)==1 &&
       std::count_if(old.begin(),old.end(),draft)==1){
        const auto i=std::find_if(now.begin(),now.end(),draft)-now.begin();
        if(draft(old[i])&&now[i].index==0&&old[i].index==0){
            auto aligned=old;
            aligned[i]=now[i];
            if(matches(now,aligned))return DraftDelta::added;
        }
        return DraftDelta::none;
    }''')
