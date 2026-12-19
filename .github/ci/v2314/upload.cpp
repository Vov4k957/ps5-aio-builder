// SPDX-License-Identifier: MIT
// Device-free regression. The mock reads the submitted pointer ONLY when
// the matching event completes, so early reuse corrupts the comparison.
#include "ps5lm-upload2314.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <vector>
using upload2314::Ring;
using upload2314::mib;
using Bytes = std::vector<unsigned char>;
struct ggml_backend_buffer_type {} host, cpu;
struct ggml_backend_buffer { ggml_backend_buffer_type_t type; void * p; size_t size; };
struct ggml_backend {} device;
struct ggml_backend_event {
    void * dst = nullptr;
    const void * src = nullptr;
    size_t size = 0;
};
static ggml_backend_event queue;
static unsigned events, live, drains;
static size_t allocated, peak;
enum Fault { ok, bad_alloc, second_buf, ordinary, event_error, init_error, no_memory, record_error };
static Fault fault;
ggml_backend_buffer_t ggml_backend_buft_alloc_buffer(ggml_backend_buffer_type_t type, size_t n) {
    if (fault == no_memory) return nullptr;
    if (n == 2*mib && allocated) {
        if (fault == bad_alloc) throw std::bad_alloc();
        if (fault == second_buf) return nullptr;
        if (fault == ordinary) type = &cpu;
    }
    void * p = nullptr;
    if (posix_memalign(&p,4096,n)) throw std::bad_alloc();
    allocated += n;
    peak = std::max(allocated,peak);
    return new ggml_backend_buffer{type,p,n};
}
ggml_backend_buffer_type_t ggml_backend_buffer_get_type(ggml_backend_buffer_t b) { return b->type; }
size_t ggml_backend_buffer_get_size(ggml_backend_buffer_t b) { return b->size; }
void * ggml_backend_buffer_get_base(ggml_backend_buffer_t b) { return b->p; }
void ggml_backend_buffer_free(ggml_backend_buffer_t b) {
    assert(!events && !queue.size);
    allocated -= b->size;
    std::free(b->p);
    delete b;
}
ggml_backend_t ggml_backend_dev_init(ggml_backend_dev_t, const char *) {
    if (fault == init_error && events == 2) return nullptr;
    ++live;
    return &device;
}
void ggml_backend_free(ggml_backend_t b) { assert(b==&device && live==1); --live; }
ggml_backend_event_t ggml_backend_event_new(ggml_backend_dev_t) {
    if (fault==event_error && events==1 && allocated==4*mib) return nullptr;
    ++events;
    return new ggml_backend_event{};
}
void ggml_backend_event_free(ggml_backend_event_t e) { assert(!e->size); --events; delete e; }
void ggml_backend_tensor_set_async(ggml_backend_t, ggml_tensor * t, const void * src, size_t off, size_t n) {
    assert(!queue.size && n && off+n<=size_t(t->ne[0]));
    queue={static_cast<unsigned char *>(t->data)+off,src,n};
}
void ggml_backend_event_record(ggml_backend_event_t e, ggml_backend_t) {
    assert(!e->size && queue.size);
    if (fault==record_error) throw std::runtime_error("record");
    *e=queue;
    queue={};
}
void ggml_backend_event_synchronize(ggml_backend_event_t e) {
    if (e->size) std::memcpy(e->dst,e->src,e->size);
    *e={};
}
void ggml_backend_synchronize(ggml_backend_t) { ++drains; ggml_backend_event_synchronize(&queue); }
struct Reader {
    const Bytes & data;
    size_t align, at=0;
    int fail_after=-1;
    size_t read_alignment() const { return align; }
    void seek(size_t off,int whence) { assert(whence==SEEK_SET); at=off; }
    void read_raw_unsafe(void * dst,size_t n) {
        assert(at+n<=data.size() && uintptr_t(dst)%align==0 && n%align==0);
        if (fail_after==0) throw std::runtime_error("read");
        if (fail_after>0) --fail_after;
        std::memcpy(dst,data.data()+at,n);
        at+=n;
    }
};
struct Weight { size_t offs; };
static void tensor(Ring & ring, size_t & buffer_idx, Reader * file, Weight * weight, ggml_tensor * cur, size_t n_size) {
    size_t alignment;
#include "transfer.inc"
    assert(data_read==n_size);
}
static void clean() { assert(!live && !allocated && !events && !queue.size); }
static void compare(const Bytes & data,bool wide,size_t align) {
    peak=0;
    Ring ring;
    const size_t legacy=align==1?mib:mib+align*2;
    assert(ring.open(nullptr,&host,wide,align,legacy));
    assert(ring.count==(wide && align==1 ? 2 : 4));
    assert(ring.capacity==(wide && align==1 ? 2*mib : legacy));
    Reader file{data,align};
    size_t index=0,bytes=0,chunks=0;
    std::vector<Bytes> results;
    std::vector<Weight> weights;
    for (size_t len : {size_t(1),mib-1,mib,mib+1,2*mib-1,2*mib,2*mib+1,9*mib+131, size_t(13)}) {
        Weight w{37+results.size()*7};
        weights.push_back(w);
        results.emplace_back(len+2,0xa5);
        ggml_tensor t{};
        t.data=results.back().data()+1;
        t.ne[0]=len;
        tensor(ring,index,&file,&w,&t,len);
        bytes+=len;
        chunks+=(len+ring.capacity-1)/ring.capacity;
    }
    assert(ring.bytes==bytes && (align!=1 || (ring.chunks==chunks && peak==4*mib)));
    ring.finish(wide,false,false,align,results.size());
    clean();
    for (size_t i=0;i<results.size();++i) {
        const auto & b=results[i];
        assert(b.front()==0xa5 && b.back()==0xa5);
        assert(!std::memcmp(data.data()+weights[i].offs,b.data()+1,b.size()-2));
    }
}
int main() {
    Bytes data(10*mib);
    unsigned state=42;
    for(auto & c:data) {state=1664525u*state+1013904223u; c=state>>24;}
    compare(data,false,1);
    compare(data,true,1);
    compare(data,true,4096);
    for (auto f:{bad_alloc,second_buf,ordinary,event_error,init_error,no_memory}) {
        fault=f;
        peak=0;
        Ring ring;
        const auto b=ring.open(nullptr,&host,true,1,mib);
        assert(ring.retried && peak<=4*mib);
        if (f==no_memory) { assert(!b && !ring.count); clean(); }
        else assert(b && ring.count==4 && ring.capacity==mib && events==4);
    }
    clean();
    // Early return, I/O exception and missing record after an accepted write.
    for (auto f:{ok,second_buf,record_error}) {
        fault=f;
        Bytes dst(5*mib);
        ggml_tensor t{}; t.data=dst.data(); t.ne[0]=dst.size();
        Reader file{data,1,0,f==second_buf ? 2 : -1};
        Weight w{0};
        size_t index=0;
        try {
            Ring ring;
            assert(ring.open(nullptr,&host,true,1,mib));
            tensor(ring,index,&file,&w,&t,dst.size());
            assert(f==ok);
        } catch (const std::runtime_error &) { assert(f!=ok); }
        clean();
        const size_t copied=f==ok ? dst.size() : 2*mib;
        assert(!std::memcmp(dst.data(),data.data(),copied));
    }
    assert(drains==1);
    std::puts("Upload sizes, byte identity, fences, cleanup and fallback OK");
}
