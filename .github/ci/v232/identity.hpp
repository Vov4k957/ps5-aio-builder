// Cache only complete, versioned lists of immutable package members.
// A cache hit checks file identity and metadata, not the underlying bytes.
#pragma once
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <algorithm>
#include <memory>
#include <string>
#include <vector>
#include <sys/stat.h>
#include <chrono>
#include <thread>
#include <condition_variable>
#include <mutex>
namespace identity232 {
using U=uint64_t;
inline U clock_us(){return U(std::chrono::duration_cast<std::chrono::microseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());}
constexpr U schema=0x5053354841534801ull, composite=0x3233324747554601ull;
constexpr size_t block=256*1024, limit=65536;
struct Part {std::string path; U role,index;}; // main=1, shared PLE=2, draft=3, projector=4
struct Row {U role,index,path,dev,inode,bytes,seconds,nanos,hash;};
struct Header {U version,mode,key_version,count,check;};
static_assert(sizeof(Row)==9*sizeof(U) && sizeof(Header)==5*sizeof(U),"unexpected layout");
struct Result {
    bool ok=false, stored=false, trusted=true;
    U reused=0, hashed=0, bytes=0, meta_us=0, hash_us=0;
    const char* reason="cold";
};
template<class S> auto ns(const S&s,int)->decltype(U(s.st_mtim.tv_nsec)){return s.st_mtim.tv_nsec;}
template<class S> auto ns(const S&s,long)->decltype(U(s.st_mtimespec.tv_nsec)){return s.st_mtimespec.tv_nsec;}
inline U ns(...){return 0;}
template<class H> U digest(const void*p,size_t n){H h;h.update(p,n);return h.checksum();}
template<class H> bool inspect(const Part&p,Row&r){
    struct stat st{};
    if(::stat(p.path.c_str(),&st)||!S_ISREG(st.st_mode)||st.st_size<=0)return false;
    r={p.role,p.index,digest<H>(p.path.data(),p.path.size()),U(st.st_dev),U(st.st_ino),
        U(st.st_size),U(st.st_mtime),ns(st,0),0};
    return true;
}
inline bool same(const Row&a,const Row&b){return !std::memcmp(&a,&b,8*sizeof(U));}
inline bool reliable(const Row&r){return r.inode && r.seconds && r.seconds<UINT64_MAX/2 && r.nanos<1000000000;}
template<class H> U check(const Header&head,const std::vector<Row>&v){
    H h;h.update(&head,4*sizeof(U));h.update(v.data(),v.size()*sizeof(Row));return h.checksum();
}
template<class H> bool load(const std::string&path,U mode,std::vector<Row>&v){
    auto f=std::fopen(path.c_str(),"rb");if(!f)return false;
    Header h{};
    bool ok=std::fread(&h,sizeof h,1,f)==1 && h.version==schema && h.mode==mode &&
        h.key_version==composite && h.count && h.count<=limit;
    if(ok){
        v.resize(size_t(h.count));
        ok=std::fread(v.data(),sizeof(Row),v.size(),f)==v.size() &&
            std::fgetc(f)==EOF && !std::ferror(f) && check<H>(h,v)==h.check;
        U last=0;
        for(size_t i=0;i<v.size();++i){
            const auto&r=v[i];
            if(!reliable(r)||!r.bytes||r.role<1||r.role>4||r.role<=last||
               (!i && r.role!=1)||((r.role==1||r.role==2)?r.index!=i:r.index!=0))ok=false;
            // Additional shards are numbered in on-disk order.
            last=r.role==2?1:r.role;
        }
    }
    if(std::fclose(f)!=0)ok=false;
    if(!ok)v.clear();
    return ok;
}
template<class H> bool save(const std::string&path,U mode,const std::vector<Row>&v){
    Header h{schema,mode,composite,U(v.size()),0};h.check=check<H>(h,v);
    const auto temp=path+".tmp";
    auto f=std::fopen(temp.c_str(),"wb");if(!f)return false;
    bool ok=std::fwrite(&h,sizeof h,1,f)==1 &&
        std::fwrite(v.data(),sizeof(Row),v.size(),f)==v.size() && std::fflush(f)==0;
    if(std::fclose(f)!=0)ok=false;
    std::vector<Row> verify;
    if(ok && load<H>(temp,mode,verify) && v.size()==verify.size() &&
       !std::memcmp(v.data(),verify.data(),sizeof(Row)*v.size()) &&
       !std::rename(temp.c_str(),path.c_str()))return true;
    std::remove(temp.c_str());return false;
}
// Sequential is the conservative console default. The bounded two-block
// path is for paired timing with identical hash order, including the tail.
template<class H> bool stream(const Part&p,Row&r,bool overlap){
    auto f=std::fopen(p.path.c_str(),"rb");if(!f)return false;
    H hash;
    auto data=std::make_unique<unsigned char[]>(block*(overlap?2:1));
    U left=r.bytes;
    if(!overlap){
        while(left){
            auto n=size_t(std::min<U>(block,left));
            if(std::fread(data.get(),1,n,f)!=n)break;
            hash.update(data.get(),n);left-=n;
        }
    }else{
        std::mutex m;std::condition_variable cv;size_t sizes[2]={};bool done=false;
        std::thread reader([&]{
            U rest=r.bytes;
            for(int i=0;rest;i^=1){
                std::unique_lock<std::mutex> lk(m);cv.wait(lk,[&]{return !sizes[i];});lk.unlock();
                auto n=size_t(std::min<U>(block,rest));
                if(std::fread(data.get()+block*i,1,n,f)!=n)break;
                rest-=n;lk.lock();sizes[i]=n;lk.unlock();cv.notify_all();
            }
            {std::lock_guard<std::mutex> lk(m);done=true;}cv.notify_all();
        });
        for(int i=0;left;i^=1){
            std::unique_lock<std::mutex> lk(m);cv.wait(lk,[&]{return sizes[i]||done;});
            auto n=sizes[i];if(!n)break;
            lk.unlock();hash.update(data.get()+block*i,n);left-=n;
            lk.lock();sizes[i]=0;lk.unlock();cv.notify_all();
        }
        reader.join();
    }
    bool ok=!left && std::fgetc(f)==EOF && !std::ferror(f);
    if(std::fclose(f)!=0)ok=false;
    if(ok)r.hash=hash.checksum();
    return ok;
}
template<class H> Result identify(const std::vector<Part>&parts,const std::string&path,
                                 U mode,bool full,H&combined,bool overlap=false){
    Result s;
    if(parts.empty()||parts.size()>limit)return s;
    auto t=clock_us();
    std::vector<Row> old,now(parts.size());
    for(size_t i=0;i<now.size();i++){
        if(!inspect<H>(parts[i],now[i])){s.reason="stat";std::remove(path.c_str());return s;}
        if(!reliable(now[i]))s.trusted=false;
    }
    if(!s.trusted)std::remove(path.c_str());
    const bool hit=s.trusted && !full && load<H>(path,mode,old);
    s.reason=!s.trusted?"metadata":full?"full":hit?"reuse":"cold";
    s.meta_us=clock_us()-t;t=clock_us();
    for(size_t i=0;i<now.size();++i){
        auto&r=now[i];
        if(hit && i<old.size() && same(r,old[i])){
            r.hash=old[i].hash;++s.reused;continue;
        }
        if(hit)s.reason="changed";
        if(!stream<H>(parts[i],r,overlap)){s.reason="read";std::remove(path.c_str());return s;}
        ++s.hashed;s.bytes+=r.bytes;
    }
    s.hash_us=clock_us()-t;t=clock_us();
    for(size_t i=0;i<now.size();i++){
        Row again{};
        if(!inspect<H>(parts[i],again)||!same(again,now[i])){s.reason="changed_during_read";std::remove(path.c_str());return s;}
    }
    s.meta_us+=clock_us()-t;
    const U pre[]={composite,mode,U(now.size())};
    combined.update(pre,sizeof pre);
    for(const auto&r:now){
        const U token[]={r.role,r.index,r.path,r.bytes,r.hash};
        combined.update(token,sizeof token);
    }
    s.ok=true;
    if(s.trusted){
        if(!s.hashed && old.size()==now.size())s.stored=true;
        else if(!(s.stored=save<H>(path,mode,now)))std::remove(path.c_str());
    }
    return s;
}
}
