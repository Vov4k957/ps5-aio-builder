// Host-side fault injection, exercising the patched functions themselves.
#include "ps5lm-v13.h"
#include "ps5lm-ssd.hpp"
#include <cassert>
#include "ps5lm-trace.hpp"
#include "gfx/font.hpp"
#include <nlohmann/json.hpp>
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
struct Mock {
 int waitSemaphores(vk::SemaphoreWaitInfo,uint64_t){return 0;}
 void resetEvent(int id){assert(id>0&&!destroyed.count(id));}
 bool fail=false; int seq=0,dupes=0; std::set<int> destroyed;
 int createEvent(int){ if(fail) throw std::runtime_error("OOM"); return ++seq; }
 void destroyEvent(int id){if(!destroyed.insert(id).second) ++dupes;}
 void destroySemaphore(int){}
};
struct Device {Mock device;} global;
struct Sem { int s=0; int value=0; };
struct Buffer{bool in_use=true; struct Cmd{void reset(){}}buf;int use_counter=0;};
struct S {Buffer* buffer; std::vector<Sem> signal_semaphores;};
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
void ggml_vk_set_event(Ctx*,int){}
void ggml_vk_ctx_end(Ctx*){}
void ggml_vk_submit(Ctx*,int){}
#include "vk.inc"

static void handles() {
 auto &c=ps5lm13::stats();
 for(int f:{0,1,2}) {
    c.failed=nullptr;
    global.device=Mock{};
    Buffer b; S st{&b,{}}; ggml_backend_vk_context ctx{&global,false,{&st}}; Item backend{&ctx};
    ggml_backend_vk_device_context d{0}; Item dev{&d}; auto p=new vk_event; auto evt=new Item{p};
    try {
        for(int j=1;j<=2;j++){
            global.device.fail=j==f;
            ggml_backend_vk_event_record(&backend,evt);
        }
        assert(!f);
    } catch (const std::runtime_error &) {
        assert(f && c.failed && p->events_submitted.empty());
        assert(p->has_event==(f==2));
        ps5lm13::fault("later");
        assert(!std::strcmp(c.failed.load(),"event_record"));
    }
    ggml_backend_vk_device_event_synchronize(&dev,evt);
    if(!f) {
        assert(c.spare==1 && !c.pending);
        global.device.fail=true; // next call must reuse the synchronized handle
        ggml_backend_vk_event_record(&backend,evt);
        assert(global.device.seq==2 && c.reused==1);
    }
    ggml_backend_vk_device_event_free(&dev,evt);
    assert(!global.device.dupes && int(global.device.destroyed.size())==global.device.seq);
    assert(c.events==0 && c.pending==0 && c.spare==0);
 }
 c.failed=nullptr;
 struct NoRoom {
    size_t capacity() const{return 0;}
    size_t size() const{return 0;}
    bool empty() const{return true;}
    void reserve(size_t){ throw std::bad_alloc(); }
    void push_back(int){assert(false);}
 };
 struct Event {bool has_event=true; int event=5; std::vector<int> events_free{8}; NoRoom events_submitted;};
 Event event;
 try {ps5lm13::next_event(event,[]{return 0;});assert(false);} catch(const std::bad_alloc &){}
 assert(event.has_event && event.event==5 && event.events_free.size()==1);
}

struct Point {
    int id_task=7,n_tokens=0,pos_min=0,pos_max=0;
    bool pinned=false;
    std::vector<uint8_t> data_tgt,data_dft,data_spec;
    std::shared_ptr<ps5lm_ssd::Ticket> ssd11;
};
static void storage(){
    using namespace ps5lm_ssd;
    Writer w;
    {
        auto cp=std::make_shared<Point>();
        cp->n_tokens=128; cp->data_tgt={1,2}; cp->data_dft={3}; cp->data_spec={4,5};
        assert(w.post(*cp,"cp")); w.finish();
        auto read=w.read<Point>(cp);
        assert(read && read->data_tgt.size()==2 && read->data_dft[0]==3 && read->data_spec[1]==5);
        assert(cp->data_tgt.empty() && w.bytes()==5);
        auto file=std::fopen("cp","r+b");assert(file);
        assert(std::fputc(9,file)==9);assert(!std::fclose(file));
        assert(!w.read<Point>(cp) && cp->ssd11->state==-1);
    }
    assert(!w.bytes());
    std::list<std::shared_ptr<const Point>> points;
    for(int i=1;i<=16;++i){
        auto p=std::make_shared<Point>(); p->n_tokens=i*128; p->pinned=i==1;
        points.push_back(p);
    }
    Pending<Point> pending;
    const auto old=points;
    auto next=std::make_shared<Point>();
    next->n_tokens=17*128;next->ssd11=std::make_shared<Ticket>();
    pending.start(next,16,384,512);pending.poll(points);
    assert(!pending.empty() && points==old);
    pending.reset();assert(points==old);
    pending.start(next,16,384,512);next->ssd11->state=-1;pending.poll(points);
    assert(pending.empty() && points==old);
    pending.start(next,16,384,512);next->ssd11->state=1;pending.poll(points);
    assert(pending.empty() && points.size()==16 && points.back()==next);
    for(int n:{128,384,512}) assert(std::any_of(points.begin(),points.end(),[&](auto &p){return p->n_tokens==n;}));
}
struct Task {int id=3;};
struct server_slot {
    Task t; Task *task=&t; int id=0;
    struct Prompt {
        int n_tokens()const{return 128;}
        struct Tokens {
            bool media=false;
            int pos_next()const{return 128;}
            bool has_media_before(int)const{return media;}
            std::vector<int> get_text_prefix(size_t n)const{return std::vector<int>(n,1);}
        } tokens;
    } prompt;
};
int llama_get_memory(int a){return a;}
int llama_memory_seq_pos_max(int a,int){return a;}
struct Cache {
    int saves=0;
    bool has(const std::vector<int>&)const{return saves!=0;}
    bool save(const std::vector<int>&prefix,int target,int draft,int,bool anchor,const std::vector<uint8_t>*s){
        assert(target==127 && draft==127 && !anchor && s && !s->empty() && prefix.size()==128);
        ++saves;return true;
    }
};
struct Server {
    int ctx_tgt=127,ctx_dft=126;
    Cache cache; Cache *sys_cache=&cache;
    std::vector<uint8_t> sys_spec_state(int){return {42};}
    bool draft_covers12(int,int n){return ctx_dft==n-1;}
#include "recovery.inc"
};
static void prefix(){
    using ps5lm13::boundary;
    assert(!boundary(-1,500,128,0,64) && !boundary(127,500,128,0,64));
    assert(!boundary(500,500,128,0,64) && !boundary(300,500,128,0,0));
    assert(boundary(159,500,128,0,64)==128 && boundary(159,500,128,4,64)==132);
    Server s; server_slot slot;
    s.recovery13(slot,128);s.ctx_dft=127;
    slot.prompt.tokens.media=true;s.recovery13(slot,128);slot.prompt.tokens.media=false;
    s.ctx_tgt=128;s.recovery13(slot,128);s.ctx_tgt=127;
    assert(!s.cache.saves);
    s.recovery13(slot,128);s.recovery13(slot,128);
    assert(s.cache.saves==1);
}
static void hints(){
    using namespace ps5lm13;
    Predictor p;
    uint16_t freq[]={12,1,4,5}; int32_t slots[]={0,4,4,4};
    assert(p.choose(2,freq,slots,4,4)==3);
    int32_t good[]={1,3},bad[]={0,2};
    assert(p.observe(2,good,2));
    for(int i=0;i<8;i++){assert(p.choose(2,freq,slots,4,4)==3);assert(!p.observe(2,bad,2));}
    for(int i=0;i<32;i++) assert(p.choose(2,freq,slots,4,4)==-2);
    assert(p.choose(2,freq,slots,4,4)==3);
    try {Verify v(true);assert(stats().verifying);throw 0;} catch(int){}
    assert(!stats().verifying);
    Window w;w.begin(0);w.verify(3,2);w.verify(1,1);w.verify(4,0);
    assert(w.rounds==3 && w.accepted==3 && w.offered==8 && w.tried[3]==1 && w.tried[1]==2);
    assert(w.pos[0]==2 && w.pos[1]==1 && !w.pos[2]);
    w.verify(7,6);w.verify(5,5);w.verify(7,7);
    assert(w.pos[4]==3 && w.tried[4]==3 && w.pos[5]==2 && w.tried[5]==2 && w.pos[6]==1 && w.tried[6]==2);
    int32_t resident[]={1,1,1,1};
    assert(p.choose(2,freq,resident,4,4)==-3);
    assert(p.choose(2,freq,nullptr,4,4)==-4);
    uint16_t cold[]={0,0,1,1};
    assert(p.choose(2,cold,slots,4,4)==-1);
    apr().four+=3; ++apr().resident; ++apr().tables; ++apr().limit;
    w.report(7,0,27,"end");
}
static void requests(){
    using namespace ps5lm_trace;
    using H=std::map<std::string,std::string>;
    assert(retry_header(H{{"X-Stainless-Retry-Count","2"}})==2);
    assert(retry_header(H{{"x-stainless-retry-count","0"}})==0);
    for(const char *v:{"","-1","1.0","0123","0x2"})
        assert(retry_header(H{{"X-STAINLESS-RETRY-COUNT",v}})==-1);
    assert(retry_header(H{{"unrelated","1"}})==-1);
    Recent ring;
    const auto tag=input_tag(std::vector<int>{4,3,2},1);
    assert(tag && tag!=input_tag(std::vector<int>{4,3,2},2));
    assert(!input_tag(std::vector<int>{},1));
    assert(ring.note(tag,4,100).task==-1);
    assert(ring.note(0,5,101).task==-1);
    assert(ring.note(tag,6,102).task==4);
    assert(ring.note(tag,7,500000000).task==-1);
    for(int i=0;i<16;++i) ring.note(i+1,i+8,500000001+i);
    assert(ring.note(tag,33,500000020).task==-1);
    auto msg=[](const char* role,const char *s){return nlohmann::json{{"role",role},{"content",s}};};
    auto hints=nlohmann::json::array();
    auto label=[&](){return std::string(kind(nlohmann::json{{"messages",hints}}));};
    hints.push_back(msg("user","Managed memory has TWO directories. Choose which one to write each memory into"));
    assert(label()=="memory_hint");
    hints.push_back(msg("user","[SUGGESTION MODE: Suggest what the user might naturally type next.]"));
    assert(label()=="suggestion_hint");
    hints.push_back(msg("user","ordinary"));
    assert(label()=="unclassified");
}
static void fragments(){
    constexpr int64_t M=1<<20;
    int calls=0;
    auto probe=[&](int64_t a,int64_t b,int64_t *at,size_t *sz) {
        ++calls; *at=a; *sz=size_t(b-a)/2;
    };
    auto f=ps5lm13::fragmentation(32*M,8*M,12*M,probe);
    assert(f.valid && f.outside==10*M && f.ranges==3 && calls==2);
    f=ps5lm13::fragmentation(32*M,0,32*M,probe);
    assert(f.valid && !f.outside && f.ranges==1 && calls==2);
    assert(!ps5lm13::fragmentation(32*M,24*M,16*M,probe).valid);
    assert(!ps5lm13::fragmentation(32*M,8*M,12*M,[](int64_t a,int64_t,int64_t *at,size_t *sz){
        *at=a-1;*sz=100;
    }).valid);
}
static void disk_reasons(){
    auto t=std::make_shared<ps5lm_ssd::Ticket>(); t->path="verify";
    const char *why=nullptr;
    auto read=[&](const char *expect) {
        Point p;p.data_tgt.resize(2);p.data_dft.resize(1);p.data_spec.resize(1);
        assert(!ps5lm_ssd::io(t,p,true,why) && !std::strcmp(why,expect));
    };
    read("open");
    auto data=[](const char *s){auto f=std::fopen("verify","wb");assert(f);std::fputs(s,f);assert(!std::fclose(f));};
    data("1");read("target_io");
    data("12");read("draft_io");
    data("123");read("spec_io");
    data("1234");read("checksum");
    Point cp;cp.data_tgt={'1','2'};cp.data_dft={'3'};cp.data_spec={'4'};
    assert(ps5lm_ssd::io(t,cp,false,why));
    data("12345");read("trailing");assert(!std::remove("verify"));
}
static void font_lifetime(){
    using namespace hui::gfx;
    namespace ff=hui::gfx::font_format;
    ff::Header h{ff::kMagic,ff::kVersion,32,32,16,2,12,-4,0,1,0};
    ff::Glyph g{0x0410,1,1,7,9,0,0,8};
    std::string blob(reinterpret_cast<const char*>(&h),sizeof(h));
    blob.append(reinterpret_cast<const char*>(&g),sizeof(g));
    blob.append(32*32,'a');
    Font f;assert(f.load(blob) && f.atlas().size()==1024);
    std::vector<GlyphQuad> a,b;
    const auto w=f.layout("АА",0,16,16,Align::left,a);
    f.discard_atlas_pixels();
    assert(f.atlas().capacity()==0 && w>0 && f.has_glyph(g.codepoint));
    assert(w==f.layout("АА",0,16,16,Align::left,b));
    assert(a.size()==2 && b.size()==2 && a[1].u1==b[1].u1 && a[1].x0==b[1].x0);
}
static void memory_usage(){
    using namespace ps5lm13;
    Banks<2> sync;
    Count one{0},live{0};
    sync.set(0,6,one,live);
    sync.set(1,8,one,live);
    sync.set(0,0,one,live);
    sync.set(0,3,one,live);
    assert(one==8 && live==14 && sync.live==11);
    Banks<6> pf;
    one=live=0;
    for(int i=0;i<6;++i) pf.set(i,5,one,live);
    pf.set(2,0,one,live);pf.set(2,3,one,live);
    assert(live==30 && pf.live==28 && one==5);
    assert(lattice_rows(2048,256,true,true)==1);
    assert(lattice_rows(2048,4,true,false)==4);
    assert(lattice_rows(2048,8,true,false)==8);
    assert(lattice_rows(2048,16,true,false)==16);
    assert(lattice_rows(2048,0,true,false)==2048);
    assert(lattice_rows(2048,256,false,true)==2048);
}
static void reuse(){
    using namespace ps5lm_ssd;
    Writer w;
    auto &m=ps5lm13::memory();
    const auto before=m.ckpt_reuse.load();
    {
        ReadScratch<Point> scratch;
        const uint8_t *base=nullptr;
        for(int i=0;i<16;++i){
            auto cp=std::make_shared<Point>();
            cp->n_tokens=128*(i+1);
            cp->data_tgt.assign(65536,uint8_t(i));
            cp->data_dft.assign(8192,uint8_t(100+i));
            cp->data_spec.assign(4,1);
            assert(w.post(*cp,"slot"));
            w.finish();
            assert(!m.ckpt_write && m.ckpt_write_peak>=73732);
            auto view=w.read<Point>(cp,1,&scratch);
            assert(view && view->data_tgt.back()==i && view->data_dft[0]==100+i);
            if(!i) base=view->data_tgt.data();
            assert(view->data_tgt.data()==base);
        }
        assert(m.ckpt_reuse==before+15);
        const auto first=scratch.buf;
        auto second=scratch.acquire();
        assert(second!=first && first->data_tgt[0]==15);
    }
    assert(m.ckpt_read==0 && !w.bytes());
}
int main(){
    font_lifetime(); memory_usage(); reuse();
    handles(); storage(); prefix(); hints(); requests(); fragments(); disk_reasons();
    std::puts("V13 host checks passed");
}
