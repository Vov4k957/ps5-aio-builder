"""SD2 integration at the final, post-Fast68 layer."""
from pathlib import Path
from edit import once

def text(name):
    return Path(__file__).with_name(name).read_text()

header='#include "ps5lm-sd2.hpp"\n'

def headless(t):
    # Dispatch by executable before touching the return reservation. K1 belongs
    # exclusively to klein.bin. A misrouted argv must never load LM weights.
    t=once(t,'int main(int argc15, char **argv15) {',text('klein-check.inc')+'''int main(int argc15, char **argv15) {
    if(argc15<0 || (argc15 && !argv15))return 1;
    for(int i=0;i<argc15;++i)
        if(argv15[i] && (!std::strncmp(argv15[i],"DX1|",4) || !std::strncmp(argv15[i],"K1|",3) || !std::strncmp(argv15[i],"WEB|",4)))return 1;''')
    collected='    if(full){linkSettings.collect2();linkSettings.sd.collect(data_root());}'
    t=once(t,collected,collected+'''
    const bool sd2_return=!linkSettings.sd2_record.empty();
    const auto pack244=identity232::marker(sandbox_path("/app0"));
    const bool combined244=!pack244.empty() && access(sandbox_path("/app0/klein.json").c_str(),F_OK)==0;
    if(sd2_return && !combined244)return 1;''')
    t=once(t,'    const auto choice=local_screen?take_request_file(g_files.choice):std::string{};',
           '''    if(sd2_return && !externalSD1)return 1;
    const auto choice=local_screen?take_request_file(g_files.choice):std::string{};''')
    # Profile::open validates modules against the completed inventory. Keep it
    # there, then recheck the actual mode after this early rejection gate.
    t=once(t,'    const bool announced244=local_screen &&', '''    if(sd2_return && (menu_hint244 || !choice.empty()))return 1;
    const bool announced244=local_screen &&''')
    t=once(t,'    const auto shader_dir=data_path("radv-shader-cache");',
           '''    const auto shader_dir=data_path("radv-shader-cache")+
        (!combined244?std::string{}:"-lm-direct-v1-"+pack244);''')
    t=once(t,'    if(local_screen)pad.open();','''    const bool pad_open=local_screen && !sd2_return && choice!="package";
    if(pad_open)pad.open();
    auto pad_allowed=[&]{
        return pad_open && !linkSettings.active() && !sd2::bus.blocked();
    };''')
    t=once(t,'    if(local_screen && !menu2313 && choice.empty()){','''    if(sd2_return && (menu2313 || profile.selected.at("PS5LM_HEADLESS")!="on"))return 1;
    if(pad_allowed() && !menu2313 && choice.empty()){''')
    t=once(t,'if(local_screen)switch2313(cross_final(pad.read(samples),now,menu2313));',
             'if(pad_allowed())switch2313(cross_final(pad.read(samples),now,menu2313));')
    t=once(t,'''        const size_t count = pad.read(samples);
        if(local_screen)switch2313(cross_final(count,now,menu2313));''','''        const bool use_pad=pad_allowed();
        const size_t count = use_pad ? pad.read(samples) : 0;
        if(use_pad)switch2313(cross_final(count,now,menu2313));''')
    t=once(t,'if (feedback.rumble_strength > 0.0f) {','if (use_pad && feedback.rumble_strength > 0.0f) {')
    a='    if(linkSettings.sd.challenged && !link_settings::sd1::saved(profile)){'
    t=once(t,a,'''    if(combined244 && sd2::bus.enabled){
        auto& b=sd2::bus;
        b.mount6=sandbox_path("/app0");
        b.package6=menu6::package(b.mount6,pack244,b.package,b.run,"lm",b.hash);
        // Missing optional editor data must not lock an ordinary LM boot.
        // return_menu6 still requires the exact mount for a live reservation.
    }
'''+a)
    a='        const bool warn=alerts.observe(m,now);'
    t=once(t,a,'''        sd2::bus.sample6(sceKernelGetDirectMemorySize(),m.free,m.largest,m.complete,m.valid,
                         ps5lm13::stats().task.load());
'''+a)
    a='                         transient, total, budget, budget - total);'
    t=once(t,a,a+'''
            if(sd2::bus.enabled){
                sd2::Bus::Guard lock(sd2::bus.mu);
                sd2::bus.budget6={{"ctx",ctx},{"ub",ub},{"moe",moe},{"kv",kv},{"index",index},{"state",state},
                    {"scratch",scratch},{"compute",compute},{"resident",resident},{"vision",vision},
                    {"draft_file",draft},{"lora_files",adapters},{"transient",transient},{"total",total},
                    {"budget",budget},{"remaining",budget-total},{"unit","MiB"}};
            }''')
    a='                const auto ready244=ps5lm13::us();'
    t=once(t,a,a+'''
                if(combined244 && sd2::bus.enabled){
                    auto& b=sd2::bus;sd2::Bus::Guard lock(b.mu);
                    const auto settings6=menu6::small(g_files.settings,65536);
                    if(!settings6.empty())b.settings6=b.hash(settings6);
                    b.launch6={{"schema","ps5lm-launch-v1"},{"run",b.run},{"epoch",b.epoch},
                        {"stage","A"},{"protocol","Link1"},{"base",49},{"local",local_screen},{"menu",menu2313},
                        {"override",!choice.empty()},{"temporary",profile.temporary15},{"boot_step",b.step},
                        {"requested",profile.selected.at("PS5LM_HEADLESS")=="on"},
                        {"saved",profile.confirmed.at("PS5LM_HEADLESS")=="on"},{"catalog_sha256",ltrial::catalog},
                        {"model",serving},{"held_restart",ps5lm13::restart_needed()},{"pristine",!b.touched},
                        {"projector_loaded",b.slot6.is_object()?sd2::J(b.model6):sd2::J(nullptr)},
                        {"ready_us",ready244-entered244},{"post_scan_us",ready244-scanned244},
                        {"memory",b.memory6},{"launch_order_valid",entered244<=scanned244 && scanned244<=ready244},
                        {"screen_absent",headless && !ui_ok},{"dflash2_target_layers",b.layers6},{"budget",b.budget6}};
                }''')
    return once(t,'        pad.tick(dt);','        if(use_pad)pad.tick(dt);')


def title(app):
    f=app/'link-settings.hpp'
    t=f.read_text()
    t=once(t,'    void boot(Profile',text('sd2-entry.inc')+'\n    void boot(Profile')
    t=once(t,'        eligible_boot=local;', '        eligible_boot=local;\n        setup2();')
    t=once(t,'            sd.resume(p,start,key,owner,step,deadline);','''            if(!sd2_record.empty()){
                if(sd.record.empty() && sd.go.empty())resume2(p,start);
                return;
            }
            sd.resume(p,start,key,owner,step,deadline);''')
    t=once(t,'    }\n    void cancel()', '        ready2(p);\n    }\n    void cancel()')
    t=once(t,'        // If an earlier load fails','''        auto& sd2bus=sd2::bus;
        sd2::Bus::Guard guard(sd2bus.mu);
        sd2bus.clean6=enabled && ready && clean(p) && clear2(p) && !failed;
        if(sd2bus.locked())return poll2(p,now,idle,failed,freeToRestart);
        // If an earlier load fails''')
    t=once(t,'        if(!wire.empty()){','''        if(!wire.empty()){
            sd2bus.nonce.clear();''')
    t=once(t,'        if(hex(ask,32)){','''        if(hex(ask,32)){
            sd2bus.nonce.clear();''')
    t=once(t,'    void cancel(){next.clear();nonce.clear();}', '''    void cancel(){
        next.clear();nonce.clear();
        sd2::Bus::Guard guard(sd2::bus.mu);
        if(sd2::bus.phase=="rolling_back")sd2::bus.handoff_failed();
    }''')
    t=once(t,'#pragma once','#pragma once\n#include <sys/mman.h>\n#include <sys/time.h>\n#include <sys/sysctl.h>\n'+header)
    f.write_text(t)
    f=app/'sd-return.inc'
    f.write_text(once(f.read_text(),'struct Return {',text('sd2-store.inc')+'\nstruct Return {'))
    f=app/'main.cpp'
    t=once(f.read_text(),'if(full)linkSettings.sd.collect(data_root());',
           'if(full){linkSettings.collect2();linkSettings.sd.collect(data_root());}')
    after='            const bool reload24=linkSettings.poll(profile,ps5lm13::us(),idle15,failed15,free15);'
    t=once(t,after,after+'\n'+text('klein-switch.inc'))
    t=once(t,'    auto announce=[&]', '''    if(linkSettings.sd.challenged){
        const auto m=measure_final();
        ps5lm13::log("klein phase=lm_resume us=%llu free_B=%llu largest_B=%llu complete=%d",
            sd2::now(),(unsigned long long)m.free,(unsigned long long)m.largest,int(m.complete && m.valid));
    }
    auto announce=[&]''')
    f.write_text(headless(t))

def server(t):
    anchor='    server_register_routes(ctx_http, routes);'
    i=t.index('static int server_run_instance(')
    t=t[:i]+once(t[i:],anchor,anchor+'\n'+text('sd2-routes.inc'))
    return header+once(t,'        return func(req);','''        return func(req);
        } catch (const sd2::Denied &) {
            auto denied=std::make_unique<server_http_res>();
            denied->status=423;denied->data="{}";return denied;''')

def http(t):
    t=once(t,'        return httplib::Server::HandlerResponse::Unhandled;\n    });','''        if(int denied=sd2::pre(req)){
            res.status=denied;res.set_content("{}","application/json");
            return httplib::Server::HandlerResponse::Handled;
        }
        return httplib::Server::HandlerResponse::Unhandled;
    });''')
    t=once(t,'        if (inference14 && ps5lm13::reject_fault(res,false)) return;', '''        sd2::Scope scope;
        auto proof=req.get_header_value("X-PS5LM-SD2-Proof");
        if(int denied=sd2::pre(req)){res.status=denied;return;}
        sd2::Foreign ordinary;
        if(!ordinary.enter(proof.empty() && req.path.rfind("/sd2/",0)!=0)){res.status=423;return;}
        if(!proof.empty()){
            if(req.path!="/v1/chat/completions"){res.status=423;return;}
            if(int denied=sd2::authorize(proof,req.body,scope)){res.status=denied;return;}
        }else if(req.has_header("X-PS5LM-SD2-Proof")){res.status=403;return;}
        if (inference14 && ps5lm13::reject_fault(res,false)) return;''')
    t=once(t,'        struct conn_impl : server_http_context::ws_conn {','''        sd2::Foreign ws68;\n        if(!ws68.enter(true))return;
        struct conn_impl : server_http_context::ws_conn {''')
    mark='    auto callback = [handler](const httplib::Request & req, httplib::Response & res) {'
    t=once(t,mark,mark+"""
        sd2::Foreign mutation68;
        if(!mutation68.enter(true)){res.status=423;return;}""")
    mark='        if (health14 && ps5lm13::reject_fault(res,true)) return;'
    t=once(t,mark,mark+"""
        sd2::Foreign read68;
        if(!read68.enter(req.path!="/health" && req.path!="/props" && req.path!="/slots" &&
                         req.path!="/metrics" && req.path!="/sd2/status")){res.status=423;return;}""")
    # Control bodies contain signatures and are not chat activity.
    pos=t.index('void server_http_context::post(')
    end=t.index('void server_http_context::ws(',pos)
    t=t[:pos]+once(t[pos:end],'const int activity = ps5lm_activity_begin ?',
                    'const int activity = ps5lm_activity_begin && req.path.rfind("/sd2/",0)!=0 ?')+t[end:]
    return header+text('sd2-http.inc')+'\n'+t

def queue(t):
    helper='''
static bool mutating68(const server_task& t){
    return t.type!=SERVER_TASK_TYPE_METRICS && t.type!=SERVER_TASK_TYPE_SLOT_GET &&\n           t.type!=SERVER_TASK_TYPE_NEXT_RESPONSE;
}
'''
    t=once(t,'static bool independent17',helper+'static bool independent17')
    t=once(t,'    GGML_ASSERT(task.id != -1);','''    GGML_ASSERT(task.id != -1);
    if(!sd2::bus.enqueue(mutating68(task),independent17(task),task.id))return -423;''')
    a='int server_queue::post(std::vector<server_task> && tasks, bool front) {\n    std::unique_lock<std::mutex> lock(mutex_tasks);'
    t=once(t,a,a+'''
    auto count=std::count_if(tasks.begin(),tasks.end(),mutating68);
    if(!sd2::bus.enqueue(count,tasks.size()==1 && independent17(tasks.front()),
                         tasks.size()==1?tasks.front().id:-1))return -423;''')
    a='void server_queue::defer(server_task && task) {\n    std::unique_lock<std::mutex> lock(mutex_tasks);'
    t=once(t,a,a+'''
    if(!sd2::bus.enqueue(mutating68(task),false,task.id)){
        sd2::Bus::Guard guard(sd2::bus.mu);sd2::bus.hold();return;
    }''')
    # Count remains outstanding while the mutex is released, also when the
    # callback declines a task and it moves to the unhandled list.
    t=once(t,'        if (!callback_new_task(std::move(task), is_yielding)) {','''        const bool changed68=mutating68(task);
        if (!callback_new_task(std::move(task), is_yielding)) {''')
    t=once(t,'            queue_tasks_unhandled.push_back(std::move(task));\n        }',
           '            queue_tasks_unhandled.push_back(std::move(task));\n        }else if(changed68)sd2::bus.done();')
    t=once(t,'        return task.id == id_target;','''        if(task.id==id_target && mutating68(task))sd2::bus.done();
        return task.id == id_target;''')
    for var in ['task','tasks']:
        line='queue_tasks.post(std::move('+var+'), front);'
        t=once(t,line,'if('+line[:-1]+'''==-423){
        queue_results.remove_waiting_task_ids(id_tasks);
        id_tasks.clear();states.clear();cancelled=true;
        throw sd2::Denied{};
    }''')
    return header+t

def context(t):
    t=once(t,'        res->ok(props15);','        sd2::bus.props(props15);\n        res->ok(props15);')
    a='    bool process_single_task(server_task && task, bool is_yielding) {'
    t=once(t,a,a+'''
        if(task.type!=SERVER_TASK_TYPE_METRICS && task.type!=SERVER_TASK_TYPE_SLOT_GET &&
           task.type!=SERVER_TASK_TYPE_NEXT_RESPONSE && !sd2::bus.begin(task.id)){
            send_error(task,"SD2 locked",ERROR_TYPE_UNAVAILABLE);return true;
        }''')
    defer='queue_tasks.defer(std::move(task));'
    if t.count(defer)!=6:raise ValueError('review deferred tasks')
    t=t.replace(defer,"""if(sd2::bus.refuse_defer(task.id)){
                            send_error(task,"SD2 cannot defer",ERROR_TYPE_UNAVAILABLE);return true;
                        }
                        """+defer)
    a='    void send_error(const server_task & task, const std::string & error, const enum error_type type = ERROR_TYPE_SERVER) {'
    t=once(t,a,a+'\n        sd2::bus.error(task.id);')
    a='    void send_final_response(server_slot & slot) {'

    t=once(t,a,a+'\n        sd2::bus.final(slot.task->id);')
    a='            int active13=task->id;'
    t=once(t,a,'            sd2::bus.release(task->id,aborted13 || perf15.cancelled);\n'+a)
    a='            bool saved   = false;\n            queue_tasks.yield_to_queue'
    t=once(t,a,'            sd2::Saving saving68;\n'+a)
    a='            if (saved) {\n                if (slot.idle_backoff244.count)'
    t=once(t,a,'            sd2::bus.saved(saved && !aborted);\n'+a)
    return header+t
