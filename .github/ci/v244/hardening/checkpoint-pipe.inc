// Borrowed only for Writer::post on the thread that owns the llama context.
// The SSD worker receives blocks, never a backend pointer or a server callback.
struct Target244 {
    using Write = bool (*)(const void *,size_t,void *);
    using Acquire = void *(*)(size_t,size_t *,void *);
    using Commit = bool (*)(size_t,void *);
    size_t bytes;
    std::function<size_t(Write,Acquire,Commit,void *)> save;
    std::function<bool()> stop;
};

struct Pipe244 {
    struct Block {
        std::unique_ptr<uint8_t[]> bytes{new uint8_t[chunk15]};
        size_t used=0;
        uint8_t *data() { return bytes.get(); }
        size_t size() const { return used; }
    };
    static constexpr size_t capacity=2*chunk15;
    Block blocks[2];
    std::mutex mutex;
    std::condition_variable changed;
    size_t queued=0;
    bool done=false,failed=false;

    // Until a block is submitted, only the producer touches it. It cannot
    // reuse a submitted block until the worker has written AND hashed it.
    struct Producer {
        Pipe244 &pipe;
        const Target244 &source;
        Ticket &ticket;
        size_t index=0, total=0, granted=0;
        bool rejected=false;

        bool stopped() {
            if (source.stop()) ticket.cancel();
            return ticket.cancelled();
        }
        void submit() {
            std::lock_guard<std::mutex> lock(pipe.mutex);
            ++pipe.queued;
            index^=1;
            pipe.changed.notify_one();
        }
        uint8_t *acquire(size_t need,size_t &avail) {
            if (!need) { avail=chunk15; return nullptr; } // batch capacity query
            if (rejected || granted) {
                rejected=true;
                throw std::runtime_error("invalid checkpoint acquire");
            }
            rejected=true; // sticky on exception, even if a callback ignores the error
            for (;;) {
                if (stopped() || need>chunk15 || need>source.bytes-total)
                    throw std::runtime_error("checkpoint stopped or oversized");
                std::unique_lock<std::mutex> lock(pipe.mutex);
                if (pipe.failed) throw std::runtime_error("checkpoint consumer failed");
                if (pipe.queued==2) {
                    pipe.changed.wait_for(lock,std::chrono::milliseconds(10));
                    continue;
                }
                Block &b=pipe.blocks[index];
                avail=std::min(chunk15-b.used,source.bytes-total);
                if (need<=avail) {
                    granted=avail;
                    rejected=false;
                    return b.data()+b.used;
                }
                lock.unlock();
                submit(); // a tensor batch must be contiguous
            }
        }
        bool commit(size_t n) {
            if (rejected || !n || n>granted) { rejected=true; return false; }
            granted=0;
            Block &b=pipe.blocks[index];
            b.used+=n;
            total+=n;
            if (b.used==chunk15 || total==source.bytes) submit();
            return true;
        }
        bool write(const void *src,size_t n) {
            if (rejected || granted || (n && !src) || n>source.bytes-total) { rejected=true; return false; }
            auto p=static_cast<const uint8_t *>(src);
            while (n) {
                size_t avail=0;
                auto dst=acquire(1,avail);
                const auto take=std::min(avail,n);
                std::memcpy(dst,p,take);
                if (!commit(take)) return false;
                p+=take;
                n-=take;
            }
            return true;
        }
    };

    bool produce(const Target244 &source,Ticket &ticket) {
        Producer p{*this,source,ticket};
        bool ok=false;
        try {
            const size_t n=source.save(
                [](const void *s,size_t len,void *u){return static_cast<Producer *>(u)->write(s,len);},
                [](size_t min,size_t *avail,void *u)->void *{return static_cast<Producer *>(u)->acquire(min,*avail);},
                [](size_t len,void *u){return static_cast<Producer *>(u)->commit(len);},&p);
            ok=!p.rejected && !p.granted && n==source.bytes && p.total==n && !p.stopped();
        } catch (...) {}
        std::lock_guard<std::mutex> lock(mutex);
        done=true;
        failed=failed || !ok;
        changed.notify_one();
        return !failed;
    }
    bool drain(File16 &f,uint64_t &hash,Times14 &times,const Ticket &ticket) {
        size_t index=0;
        std::unique_lock<std::mutex> lock(mutex);
        for (;;) {
            changed.wait(lock,[&]{return queued || done || failed;});
            if (failed || ticket.cancelled()) return false;
            // Do not write either appendix before the producer's final count.
            if (!queued) return done && times.bytes==ticket.sizes[0];
            Block &b=blocks[index];
            lock.unlock();
            if (!transfer(f,b,false,hash,times,ticket)) return false;
            lock.lock();
            b.used=0;
            --queued;
            index^=1;
            changed.notify_one();
        }
    }
    void consumer_exit() {
        // An open, transfer or allocation failure can precede the first
        // callback or leave the producer blocked on two full blocks.
        std::unique_lock<std::mutex> lock(mutex);
        if (!done) {
            failed=true;
            changed.notify_one();
            changed.wait(lock,[&]{return done;});
        }
    }
};
