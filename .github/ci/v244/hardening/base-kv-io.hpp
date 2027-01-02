// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "ps5lm-sd2.hpp"
#include "../../vendor/hash/sha256/sha256.h"
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#if defined(_WIN32) && defined(SD2_KV_HOST_TEST)
#include <direct.h>
#include <io.h>
#endif

namespace sd2 {
// Outside the public slots directory. No user-supplied file or overwrite.
struct KVFiles {
    const string dir;
    explicit KVFiles(const string& id):
#if defined(_WIN32) && defined(SD2_KV_HOST_TEST)
        dir(hex(id,32)?"./.lm68-kv-"+id:""){}
    static constexpr int flags=O_BINARY;
    static bool sync(int fd){return ::_commit(fd)==0;}
    bool directory(bool create=false)const{
        struct stat s{};
        return !dir.empty() && (!create || !::_mkdir(dir.c_str())) &&
               !::stat(dir.c_str(),&s) && S_ISDIR(s.st_mode);
    }
#else
        dir(hex(id,32)?"/data/.lm68-kv-"+id:""){}
    static constexpr int flags=O_NOFOLLOW;
    static bool sync(int fd){return ::fsync(fd)==0;}
    bool directory(bool create=false)const{
        if(dir.empty() || (create && ::mkdir(dir.c_str(),0700)))return false;
        int fd=::open(dir.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
        if(fd<0)return false;
        struct stat s{};
        bool ok=!::fstat(fd,&s) && S_ISDIR(s.st_mode) && (s.st_mode&07777)==0700 &&
            s.st_uid==::geteuid() && sync(fd);
        if(::close(fd) || !ok)return false;
        if(!create)return true;
        fd=::open("/data",O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
        if(fd<0)return false;
        ok=sync(fd);
        return !::close(fd) && ok;
    }
#endif
    string path()const{return dir+"/state.bin";}
    // Hash only the private slot image. Never walk model files or the index.
    string read(const string& path,U bytes,string* text=nullptr,bool flush=false,J* sections=nullptr)const{
        if(!directory())return {};
        int fd=::open(path.c_str(),flags|(flush?O_RDWR:O_RDONLY));
        if(fd<0)return {};
        struct stat s{},after{};
        bool ok=(!flush || sync(fd)) && !::fstat(fd,&s) && S_ISREG(s.st_mode) &&
            s.st_size>0 && (text?s.st_size<=8192:U(s.st_size)==bytes);
#if !defined(_WIN32) || !defined(SD2_KV_HOST_TEST)
        ok=ok && s.st_uid==::geteuid() && s.st_nlink==1 && (s.st_mode&07777)==0600;
#endif
        sha256_t h;
        sha256_init(&h);
        sha256_t parts[3];U ends[3]{};
        if(sections){
            ends[0]=sections->at("target_B").get<U>();
            ends[1]=ends[0]+sections->at("checkpoints_B").get<U>();
            ends[2]=ends[1]+sections->at("draft_B").get<U>();
            if(ends[2]!=bytes)ok=false;
            for(auto& part:parts)sha256_init(&part);
        }
        unsigned char block[16384];
        U left=ok?U(s.st_size):0;
        while(ok && left){
            auto n=::read(fd,block,std::min<U>(sizeof block,left));
            if(n<0 && errno==EINTR)continue;
            if(n<=0){ok=false;break;}
            sha256_update(&h,block,size_t(n));
            if(sections){
                const U pos=bytes-left;
                for(int i=0;i<3;++i){
                    auto begin=std::max(pos,i?ends[i-1]:U(0)),end=std::min(pos+U(n),ends[i]);
                    if(end>begin)sha256_update(&parts[i],block+(begin-pos),size_t(end-begin));
                }
            }
            if(text)text->append(reinterpret_cast<char*>(block),size_t(n));
            left-=U(n);
        }
        ok=ok && !::read(fd,block,1) && !::stat(path.c_str(),&after) &&
            after.st_size==s.st_size && after.st_mtime==s.st_mtime &&
            after.st_ino==s.st_ino && after.st_mode==s.st_mode;
#if !defined(_WIN32) || !defined(SD2_KV_HOST_TEST)
        ok=ok && after.st_dev==s.st_dev;
#endif
        if(::close(fd) || !ok)return {};
        unsigned char out[32];
        sha256_final(&h,out);
        string digest;
        for(auto c:out){
            digest+="0123456789abcdef"[c>>4];
            digest+="0123456789abcdef"[c&15];
        }
        if(sections){
            int i=0;
            for(auto name:{"target","checkpoints","draft"}){
                auto size=ends[i]-(i?ends[i-1]:0);
                sha256_final(&parts[i++],out);
                string part;
                for(auto c:out){part+="0123456789abcdef"[c>>4];part+="0123456789abcdef"[c&15];}
                (*sections)[name]=J{{"bytes",size},{"sha256",size?J(part):J(nullptr)}};
            }
        }
        return digest;
    }
    string commit(const string& leaf,const J& value)const{
        string data=value.dump(),file=dir+"/"+leaf;
        if(data.empty() || data.size()>8192 || !directory())return {};
        int fd=::open(file.c_str(),flags|O_WRONLY|O_CREAT|O_EXCL,0600);
        if(fd<0)return {};
        bool ok=::write(fd,data.data(),data.size())==ssize_t(data.size()) && sync(fd);
        if(::close(fd) || !ok || !directory())return {};
        string copy;
        auto digest=read(file,0,&copy);
        return copy==data && digest==bus.hash(data)?digest:string{};
    }
    J receipt(const string& leaf,const string& expected)const{
        string data;
        if(!hex(expected,64) || read(dir+"/"+leaf,0,&data)!=expected)return {};
        return J::parse(data,nullptr,false);
    }
    bool verify(BaseKV& k,const string& abi,bool released)const{
        auto s=receipt("save.json",k.save);
        if(!s.is_object() || s.at("id")!=k.id || s.at("abi")!=abi ||
           s.at("sha256")!=k.image || !hex(k.image,64))return false;
        const auto packet=s.at("packet").get<string>();
        if(!bus.verify(packet) || !k.match_save(fields(packet)))return false;
        const auto& info=s.at("image");
        const auto n=info.at("bytes").get<U>();
        if(!n || info.at("complete")!=true || read(path(),n)!=k.image)return false;
        if(released){
            auto r=receipt("release.json",k.release);
            if(!r.is_object() || r.at("empty_guard")!=k.empty)return false;
            const auto control=r.at("packet").get<string>();
            if(!bus.verify(control) || !k.match_control(fields(control),"kv-release"))return false;
        }
        k.info=info;
        return true;
    }
};
} // namespace sd2
