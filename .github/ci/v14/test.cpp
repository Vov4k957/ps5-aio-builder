// Host-side fault injection, exercising the patched functions themselves.
#include "ps5lm-v13.h"
#include "ps5lm-ssd.hpp"
#include <cassert>
#include <map>
#include <vector>
#include <set>
#include <cstdio>
#include <stdexcept>
#define VK_LOG_DEBUG(a)
#define VK_CHECK(call,op,device) assert((call)==0)
namespace vk {
    using Semaphore=int;
    struct SemaphoreWaitFlags{};
    struct SemaphoreWaitInfo{ SemaphoreWaitFlags f; Semaphore sem; uint64_t value; };
}
// Fail if the driver is asked to reset an event that the target
// command stream may still consume, or to signal a dirty handle.
static std::set<int> signaled, in_use;
struct Mock {
 bool fault=false;
 int waitSemaphores(vk::SemaphoreWaitInfo info,uint64_t){
    if(fault) throw std::runtime_error("synchronization failed");
    if(info.sem==1) in_use.clear(); // target write has completed
    return 0;
 }
 void resetEvent(int id){assert(id>0&&!destroyed.count(id)&&!in_use.count(id)&&signaled.erase(id)==1);}
 bool fail=false; int seq=0,dupes=0; std::set<int> destroyed;
 int createEvent(int){ if(fail) throw std::runtime_error("OOM"); return ++seq; }
 void destroyEvent(int id){if(!destroyed.insert(id).second) ++dupes;}
 void destroySemaphore(int){}
};
struct Device {Mock device;bool async_use_transfer_queue=false;} global;
struct Sem { int s=0; int value=0; };
struct Buffer{bool in_use=true; struct Cmd{void reset(){}}buf;int use_counter=0;};
struct S {Buffer* buffer; std::vector<Sem> signal_semaphores,wait_semaphores;};
struct vk_event {bool has_event=false; int event=0;std::vector<int> events_free,events_submitted; Sem tl_semaphore; Buffer *cmd_buffer=nullptr; int cmd_buffer_use_counter=0;};
struct Item {void* context;};
using ggml_backend_t=Item*;using ggml_backend_dev_t=Item*;using ggml_backend_event_t=Item*;
struct ggml_backend_vk_device_context {int device;};
struct Ctx {S *s; void reset(){}};
using vk_context=Ctx*;
struct ggml_backend_vk_context {Device *device;bool submit_pending=false;Ctx compute_ctx;};
Device *ggml_vk_get_device(int){return &global;}
void ggml_vk_submit_transfer_ctx(ggml_backend_vk_context*){}
vk_context ggml_vk_get_compute_ctx(ggml_backend_vk_context*c){return &c->compute_ctx;}
void ggml_vk_set_event(Ctx*,int id){assert(signaled.insert(id).second);}
void ggml_vk_ctx_end(Ctx*){}
void ggml_vk_submit(Ctx*,int){}
vk_context ggml_vk_get_transfer_ctx(ggml_backend_vk_context*c){return &c->compute_ctx;}
int n_gpu_wait=0;
void ggml_vk_wait_events(vk_context,std::vector<int> v){assert(v.size()==1 && v[0]>0);assert(signaled.count(v[0])); in_use.insert(v[0]); ++n_gpu_wait;}
#include "vk.inc"


struct Response {
    int status=200;
    std::map<std::string,std::string> headers;
    std::string body;
    void set_header(const char *k,const char *v){ headers[k]=v; }
    void set_content(const char *v,const char *type){ assert(!std::strcmp(type,"application/json")); body=v; }
};

static void exchange(){
    using namespace ps5lm13;
    auto & c=stats();
    Buffer b;
    S st{&b,{},{}};
    ggml_backend_vk_context ctx{&global,false,{&st}};
    Item backend{&ctx};
    ggml_backend_vk_device_context d{0};
    Item dev{&d};
    auto pw=new vk_event,pr=new vk_event;
    pw->tl_semaphore.s=1; pr->tl_semaphore.s=2;
    auto written=new Item{pw},read=new Item{pr};
    unsigned pending=0;
    int rounds=0;
    auto step=[&](int size){
        if(pr->has_event) ggml_backend_vk_event_wait(&backend,read);
        ggml_backend_vk_event_record(&backend,written);
        ++c.writes14;
        for(int i=0;i<size;i+=256) {
            ggml_backend_vk_device_event_synchronize(&dev,written);
            ggml_backend_vk_event_record(&backend,read);
            read_recorded(pending,[&]{ggml_backend_vk_device_event_synchronize(&dev,read);});
            assert(c.pending<=63 && c.events<=67 && c.high<=67);
        }
        st.signal_semaphores.clear();
        st.wait_semaphores.clear();
    };
    auto request=[&](std::initializer_list<int> sizes,int count){
        for(int n:sizes) step(n);
        for(int i=0;i<count;++i) step(4);
        rounds+=count;
        assert(!restart_needed() && in_use.empty());
    };
    Response ready;
    assert(!reject_fault(ready,true) && !reject_fault(ready,false) && ready.body.empty());
    request({2048,2048,2048,2048,2048,140,1800,7},32);
    request({1072,5},8306);
    request({3,1040,5},2035);
    assert(rounds==10373 && c.reads14==10436 && c.writes14==10386);
    global.async_use_transfer_queue=true;
    global.device.fail=true; // once warm no more allocation may be required
    request({},30000);
    assert(rounds>12000 && c.drains14==c.reads14/64 && c.high==67);
    request({3,1024,5},256);
    assert(n_gpu_wait==int(c.writes14)-1 && c.pending==c.reads14%64);
    assert(c.retired14==c.writes14+c.reads14-2-c.pending);
    report_events(4);
    std::printf("V14: verified %d mock rounds including follow-up, peak=%llu\n",rounds,c.high.load());

    while(pending!=63) step(4);
    // Fail on the read-channel semaphore only. No submitted read
    // may be retired or reused once the wait has failed.
    ggml_backend_vk_event_wait(&backend,read);
    ggml_backend_vk_event_record(&backend,written);
    ggml_backend_vk_device_event_synchronize(&dev,written);
    ggml_backend_vk_event_record(&backend,read);
    global.device.fault=true;
    const auto retired=c.retired14.load();
    try {
        read_recorded(pending,[&]{ggml_backend_vk_device_event_synchronize(&dev,read);});
        assert(false);
    } catch (const std::runtime_error &) {}
    assert(restart_needed() && !std::strcmp(c.failed.load(),"layer_read_sync"));
    assert(c.retired14==retired && pr->events_submitted.size()==64);
    fault("secondary");
    assert(!std::strcmp(c.failed.load(),"layer_read_sync"));
    Response health,post;
    assert(reject_fault(health,true) && health.status==503);
    assert(health.body.find("restart_required")!=std::string::npos);
    for(const char *path:{"/v1/chat/completions","/responses","/v1/messages","/completion","/v1/embeddings"})
        assert(inference_route(path));
    for(const char *path:{"/props","/health","/v1/chat/completions/control","/tokenize","/v1/messages/count_tokens"})
        assert(!inference_route(path));
    for(int i=0;i<17;++i) assert(reject_fault(post,false));
    assert(c.rejects14==17 && post.status==422 && post.headers.at("x-should-retry")=="false");
    assert(post.body.find("restart_required")!=std::string::npos);
    ggml_backend_vk_device_event_free(&dev,written);
    ggml_backend_vk_device_event_free(&dev,read);
    assert(c.events==0 && c.pending==0 && c.spare==0 && global.device.dupes==0);
    assert(int(global.device.destroyed.size())==global.device.seq);
}
struct Point {
    int id_task=7,n_tokens=0,pos_min=0,pos_max=0;
    bool pinned=false;
    std::vector<uint8_t> data_tgt,data_dft,data_spec;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11;
};
static void pins(){
    using namespace ps5lm_ssd;
    Writer w;
    Pending<Point> pending;
    std::list<std::shared_ptr<const Point>> points;
    for(int i=1;i<=16;++i) {
        auto p=std::make_shared<Point>(); p->n_tokens=i*2048;p->pinned=(i==1);
        p->ssd11=std::make_shared<Ticket>();p->ssd11->state=1;points.push_back(p);
    }
    const auto retained=[&](int n){
        return std::any_of(points.begin(),points.end(),[&](auto & p){return p->n_tokens==n;});
    };
    assert(!pending.can_stage(points,16,32768,37221,true));
    assert(!pending.can_stage(points,16,1024,37221,true));
    assert(!pending.can_stage(points,16,36176,37221,false));
    assert(!pending.can_stage(points,2,36176,37221,true));
    // A write that fails or gets cancelled cannot evict the previous point.
    for(int status:{-1,0}) {
        auto old=points;
        auto p=std::make_shared<Point>();p->n_tokens=36176;p->ssd11=std::make_shared<Ticket>();
        pending.start(p,16,37221,36176);
        pending.poll(points);
        assert(points==old && !pending.can_stage(points,16,37216,37221,true));
        p->ssd11->state=status;
        pending.poll(points);
        assert(points==old && pending.empty()==(status<0));
        pending.reset();
        p->ssd11->state=1;
        pending.poll(points);
        assert(points==old);
    }
    // Actual asynchronous close + publish, followed by reload of all three parts.
    for(int n:{36176,37216,39272,41376}) {
        w.finish(); pending.poll(points);
        assert(pending.can_stage(points,16,n,37221,n<=37221));
        auto p=std::make_shared<Point>();p->n_tokens=n;
        p->data_tgt={1,2};p->data_dft={3};p->data_spec={4,5};
        auto old=points;
        assert(w.post(*p,"cp-"+std::to_string(n)));
        pending.start(p,16,37221,36176);
        assert(points==old);
        w.finish(); pending.poll(points);
        assert(points.size()==16 && retained(2048) && retained(36176) && retained(n));
        if(n>=37216) assert(retained(37216));
        const auto loaded=w.read<Point>(p);
        assert(loaded && loaded->data_tgt.at(1)==2 && loaded->data_dft.at(0)==3 && loaded->data_spec.at(1)==5);
    }
    auto last=points.back();
    auto file=std::fopen(last->ssd11->path.c_str(),"r+b");
    assert(file && std::fputc(9,file)==9 && std::fclose(file)==0);
    assert(!w.read<Point>(last) && last->ssd11->state==-1);
    last.reset(); points.clear();
    assert(w.bytes()==0);
}
static void hints(){
    using namespace ps5lm13;
    HintTrial trial;
    for(int i=0;i<1024;++i){
        const bool on=i<256 || i>=768;
        assert(trial.enabled()==on);
        {
            Verify v(true,trial.enabled());
            assert(stats().verifying.load() && stats().hints14.load()==on);
            const auto prior=Delta::sample();
            if(on) ++apr().hints;
            else ++apr().disabled;
            trial.add(1,4,50,prior,Delta::sample());
        }
        assert(!stats().verifying.load() && stats().hints14.load());
    }
    assert(trial.index==4 && !trial.rounds && apr().hints==512 && apr().disabled==512);
}
int main(){pins();hints();exchange();}
