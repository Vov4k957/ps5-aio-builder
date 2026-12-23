#pragma once
#include <atomic>
#include <cstdint>
#include <string>

// Only the background presave scheduler consults this signal. The writer may
// finish on an APR worker. Never rely on errno left on the scheduler thread.
namespace idle244 {
enum Failure : unsigned { transient, denied, full, unconfirmed };
struct Signal {
    std::atomic<uint64_t> faults{0}, commits{0};
    void fail(const std::string &error,bool disk_full,bool closing) {
        const bool access = error.find("Permission denied")!=std::string::npos ||
                            error.find("Access denied")!=std::string::npos ||
                            error.find("EACCES")!=std::string::npos;
        const unsigned code=disk_full ? full : access ? denied : closing ? unconfirmed : transient;
        uint64_t old=faults.load();
        while(!faults.compare_exchange_weak(old,((old & ~uint64_t(3))+4)|code)) {}
    }
};
inline Signal &signal() {static Signal state;return state;}
inline const char *name(unsigned code) {
    switch(code) {
        case denied:return "denied";
        case full:return "full";
        case unconfirmed:return "unconfirmed";
        default:return "transient";
    }
}
struct Backoff {
    uint64_t baseline=0, recovered=0;
    int64_t turn=-1;
    unsigned count=0, reason=transient;
    bool paused=false;
    bool eligible(int64_t current) {
        if (!paused) return true;
        // An uncertain completion must never be replayed for the same turn.
        if (reason==unconfirmed && turn==current) return false;
        if (reason!=unconfirmed && recovered==signal().commits.load()) return false;
        paused=false;
        return true;
    }
    void begin() {baseline=signal().faults.load();}
    int64_t failure(int64_t current) {
        const auto event=signal().faults.load();
        const unsigned code=event==baseline ? unsigned(transient) : unsigned(event&3);
        if (code!=reason) count=0;
        reason=code;
        turn=current;
        if (count<5) ++count;
        recovered=signal().commits.load();
        paused=reason==unconfirmed || (count>=2 && (reason==denied || reason==full));
        // Also bound failures without an FTP diagnostic (including POSIX).
        if (count>=5) paused=true;
        return paused ? 0 : (30000LL << (count-1));
    }
};
}
