// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "ftp_writer.hpp"
#include "storage244.hpp"
#include "log.hpp"
#include <atomic>
#include <cstdint>

// A separate uid performs the fast writes on PS5. Do not give that uid
// directory write access to the cache or rely on its supplementary groups.
// Keep every completed payload private. Only the title can publish a part.
namespace storage244 {
inline bool module_part(const string &path) {
    const string prefix="/data/PS5LM/cache/profiles/";
    if (path.compare(0,prefix.size(),prefix)!=0) return false;
    const auto at=prefix.size();
    const auto hash_at=path.compare(at,6,"saved/")==0 ? at+6 :
                       path.compare(at,7,"trials/")==0 ? at+7 : string::npos;
    if (hash_at==string::npos || !hex(path.substr(hash_at,64),64)) return false;
    const auto leaf=hash_at+64;
    const bool kv=path.compare(leaf,4,"/kv/")==0;
    if (!kv && path.compare(leaf,5,"/sys/")!=0) return false;
    const auto file=path.substr(leaf+(kv?4:5));
    return file.size()>5 && file.size()<240 && file.compare(file.size()-5,5,".part")==0 &&
           file.find("..")==string::npos &&
           file.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_.")==string::npos &&
           file.compare(0,kv?11:4,kv?"ps5lm_ckpt_":"sys_")==0;
}

// The existing -1 contract lets the title open a POSIX fallback itself.
// Reserve its part with the same private mode even on contention or no FTP.
inline int title_route(const char *path){
    const string dest=path;
    if (dest.compare(0,sizeof("/data/PS5LM/cache/profiles/")-1,"/data/PS5LM/cache/profiles/")!=0)
        return -1;
    if (!module_part(dest)) return 0;
    const int fd=::open(path,O_CREAT|O_EXCL|O_WRONLY,0600);
    if (fd<0) return 0;
    struct stat st{};
    const bool safe=::fstat(fd,&st)==0 && S_ISREG(st.st_mode) &&
                    (st.st_mode&07777)==0600 && st.st_size==0 && st.st_nlink<=1;
    // O_EXCL proves this empty inode is ours. No other writer can add
    // directory entries here. This route never grants FTP write access.
    if (::close(fd)==0 && safe) return -1;
    ::unlink(path);
    return 0;
}

inline string transfer_name() {
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    unsigned char nonce[16];
    const int fd=::open("/dev/urandom",O_RDONLY|O_NONBLOCK);
    if (fd<0) return {};
    const bool ok=::read(fd,nonce,sizeof nonce)==ssize_t(sizeof nonce);
    if (::close(fd)!=0 || !ok) return {};
    constexpr char digits[]="0123456789abcdef";
    string path="/data/PS5LM/cache/profiles/transfer/";
    for (auto byte:nonce) {path+=digits[byte>>4];path+=digits[byte&15];}
    return path;
#else
    return {};
#endif
}

class CacheWriter final : public ps5lm::FtpWriter {
    using Base=ps5lm::FtpWriter;
    string staging,part;
    int fd=-1;
    uint64_t sent=0;
    // Shared by system, idle and checkpoint writers, for this title process
    // only. An in-flight write must still pass its own complete validation.
    static std::atomic<bool> &title_only(){
        static std::atomic<bool> disabled{false};
        return disabled;
    }
    bool unavailable(const char *stage,int code=0){
        if(!title_only().exchange(true))
            ps5lm::log_line("cache244 route=title stage=%s errno=%d transferred=%llu\n",
                stage,code,static_cast<unsigned long long>(sent));
        return false;
    }

    void discard() {
        if (fd>=0) {
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
            if (::unlink(staging.c_str())!=0) ::fchmod(fd,0600);
#else
            ::unlink(staging.c_str());
#endif
            ::close(fd);
            fd=-1;
        }
        staging.clear();
        part.clear();
        sent=0;
    }
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    bool verify_part(bool complete){
        struct stat held{},named{};
        if(::fstat(fd,&held)!=0)return unavailable("stat",errno);
        if(!S_ISREG(held.st_mode))return unavailable("type");
        if((held.st_mode&07777)!=0600)return unavailable("mode");
        if(!single_file(staging,held))
            return unavailable(held.st_nlink?"links":"link_unknown");
        if(held.st_size<0 || uint64_t(held.st_size)!=sent || (complete && !sent))
            return unavailable("size");
        if(probe(staging,&named)!=Kind::regular)return unavailable("reopen");
        if(held.st_dev!=named.st_dev || held.st_ino!=named.st_ino ||
           held.st_uid!=named.st_uid || held.st_size!=named.st_size ||
           (named.st_mode&07777)!=0600)return unavailable("identity");
        return true;
    }
#endif
    bool publish(){
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
        if(::fchmod(fd,0600)!=0)return unavailable("seal",errno);
        if(!verify_part(true))return false;
        // Failed validation must never turn into an overwrite of another
        // writer's partial file, including stale files after an interruption.
        if(probe(part)!=Kind::missing){
            ps5lm::log_line("cache244 route=blocked stage=occupied\n");
            return false;
        }
        const int finished=fd;
        fd=-1;
        if(::close(finished)!=0)unavailable("close",errno);
        else if(::rename(staging.c_str(),part.c_str())==0)return true;
        else unavailable("rename",errno);
        ::unlink(staging.c_str());
        return false;
#else
        return false;
#endif
    }
public:
    using Base::Base;
    static bool bypass(const char *path){
        if(!path || !title_only().load())return false;
        const string prefix="/data/PS5LM/cache/profiles/";
        return string(path).compare(0,prefix.size(),prefix)==0;
    }
    ~CacheWriter(){discard();}
    // The caller may choose the existing POSIX route only BEFORE begin.
    bool prepare(const char *path) {
        discard();
        const string dest=path;
        if (dest.compare(0,sizeof("/data/PS5LM/cache/profiles/")-1,"/data/PS5LM/cache/profiles/")!=0)
            return true;
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
        if (!module_part(dest) || title_only().load()) return false;
        staging=transfer_name();
        if (staging.empty())return unavailable("random");
        if (!parent("/data/PS5LM/cache/profiles/transfer",0711))return unavailable("directory");
        fd=::open(staging.c_str(),O_CREAT|O_EXCL|O_NOFOLLOW|O_RDWR,0600);
        if (fd<0)return unavailable("create",errno);
        // Inspect the empty inode before sending any payload. An incompatible
        // filesystem can use the title's exclusive route on the very first write.
        if (!verify_part(false)){discard();return false;}
        if (probe(dest)!=Kind::missing){
            ps5lm::log_line("cache244 route=blocked stage=destination\n");
            discard();
            return false;
        }
        // The directory is not listable. This random, short-lived name is
        // sent only on loopback. The writer can neither read nor replace it.
        if (::fchmod(fd,0622)!=0) {unavailable("grant",errno);discard();return false;}
        part=dest;
        return true;
#else
        return false;
#endif
    }
    bool begin(const string &path,uint64_t offset,string &err) {
        if (fd<0) return Base::begin(path,offset,err);
        if (offset!=0 || path!=part || sent!=0) return false;
        return Base::begin(staging,0,err);
    }
    bool send(const char *data,size_t n,string &err) {
        if (!Base::send(data,n,err)) return false;
        if (fd>=0) sent+=n;
        return true;
    }
    bool end(string &err) {
        bool ok=Base::end(err);
        if (ok && fd>=0 && !publish()) {
            err="profile part validation or rename failed";
            ok=false;
        }
        discard();
        return ok;
    }
    void abort() {Base::abort();discard();}
    void close() {Base::close();discard();}
    void cancel_part() {discard();}
};
}
