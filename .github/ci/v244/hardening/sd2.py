"""SD2 integration at the final, post-Fast68 layer."""
from pathlib import Path
from edit import once

def text(name):
    return Path(__file__).with_name(name).read_text()

header='#include "ps5lm-sd2.hpp"\n'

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
        if(sd2bus.locked())return poll2(p,now,idle,failed,freeToRestart);
        // If an earlier load fails''')
    t=once(t,'        if(!wire.empty()){','''        if(!wire.empty()){
            sd2bus.nonce.clear();''')
    t=once(t,'        if(hex(ask,32)){','''        if(hex(ask,32)){
            sd2bus.nonce.clear();''')
    t=once(t,'    void cancel(){next.clear();nonce.clear();}', '''    void cancel(){
        next.clear();nonce.clear();
        sd2::Bus::Guard guard(sd2::bus.mu);
        if(sd2::bus.phase=="rolling_back")sd2::bus.hold();
    }''')
    t=once(t,'#pragma once','#pragma once\n#include <sys/mman.h>\n#include <sys/time.h>\n#include <sys/sysctl.h>\n'+header)
    f.write_text(t)
    f=app/'sd-return.inc'
    f.write_text(once(f.read_text(),'struct Return {',text('sd2-store.inc')+'\nstruct Return {'))
    f=app/'main.cpp'
    t=once(f.read_text(),'if(full)linkSettings.sd.collect(data_root());',
           'if(full){linkSettings.collect2();linkSettings.sd.collect(data_root());}')
    f.write_text(t)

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
