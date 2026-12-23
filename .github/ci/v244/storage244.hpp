// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cerrno>
#include <cstdio>
#include <dirent.h>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

// Called from the title during profile setup, cache writes and confirmed Ready.
// No file copy, recursive delete, FTP command or lstat on the launch path.
namespace storage244 {
using std::string;
enum class Kind { missing, directory, regular, unsafe };
inline bool hex(const string &s,size_t n){
    return s.size()==n && s.find_first_not_of("0123456789abcdef")==string::npos;
}
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
// Some title file systems reject O_NONBLOCK on a regular file. Only retry
// a known regular object. The second open still refuses symlinks.
inline int open_read(const string &path){
    int fd=::open(path.c_str(),O_RDONLY|O_NONBLOCK|O_NOFOLLOW);
    if(fd>=0 || (errno!=EINVAL && errno!=EOPNOTSUPP))return fd;
    struct stat named{},held{};
    if(::stat(path.c_str(),&named)!=0 || !S_ISREG(named.st_mode))return -1;
    fd=::open(path.c_str(),O_RDONLY|O_NOFOLLOW);
    if(fd<0)return -1;
    if(::fstat(fd,&held)==0 && S_ISREG(held.st_mode) &&
       held.st_dev==named.st_dev && held.st_ino==named.st_ino)return fd;
    ::close(fd);
    errno=EIO;
    return -1;
}
inline bool single_file(const string &path,const struct stat &st){
    if(!S_ISREG(st.st_mode))return false;
    if(st.st_nlink==1)return true;
    // A zero descriptor count is not proof of exclusivity. Require
    // an independent positive count for that same, still named inode.
    struct stat named{};
    return st.st_nlink==0 && st.st_ino!=0 && ::stat(path.c_str(),&named)==0 &&
           S_ISREG(named.st_mode) && named.st_nlink==1 &&
           st.st_dev==named.st_dev && st.st_ino==named.st_ino && st.st_uid==named.st_uid;
}
#endif
inline Kind probe(const string &p,struct stat *out=nullptr){
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    const int fd=open_read(p);
    if(fd<0)return errno==ENOENT ? Kind::missing : Kind::unsafe;
    struct stat st{};
    const bool ok=::fstat(fd,&st)==0;
    if(::close(fd)!=0 || !ok)return Kind::unsafe;
    if(out)*out=st;
    if(S_ISDIR(st.st_mode))return Kind::directory;
    if(single_file(p,st))return Kind::regular;
#else
    (void)p;(void)out;
#endif
    return Kind::unsafe;
}
inline bool parent(const string &p,mode_t mode=0711){
    const bool fresh=::mkdir(p.c_str(),mode)==0;
    if(!fresh && errno!=EEXIST)return false;
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    const int fd=::open(p.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if(fd<0)return false;
    struct stat st{};
    bool ok=::fstat(fd,&st)==0 && S_ISDIR(st.st_mode) &&
            !(st.st_mode&0022) && (st.st_mode&0700)==0700;
    if(ok && fresh && (st.st_mode&07777)!=mode)
        ok=::fchmod(fd,mode)==0 && ::fstat(fd,&st)==0;
    if(ok)ok=(st.st_mode&mode)==mode && !(st.st_mode&07000);
    if(mode==0700 || p=="/data/PS5LM/cache/profiles/transfer")
        ok=ok && (st.st_mode&07777)==mode;
    return ::close(fd)==0 && ok;
#else
    return false;
#endif
}
inline bool names(const string &dir,std::vector<string> &out,size_t limit){
    if(probe(dir)!=Kind::directory)return false;
    DIR *d=::opendir(dir.c_str());
    if(!d)return false;
    bool ok=false;
    for(;;){
        errno=0;
        const auto *entry=::readdir(d);
        if(!entry){ok=errno==0;break;}
        const string name=entry->d_name;
        if(name=="."||name=="..")continue;
        if(out.size()>=limit||name.find('/')!=string::npos)break;
        out.push_back(name);
    }
    return ::closedir(d)==0 && ok;
}
inline string profiles(const string &base){return base+"/cache/profiles";}
inline bool layout(const string &base){
    const auto p=profiles(base);
    return parent(base+"/cache") && parent(p) && parent(p+"/saved") &&
           parent(p+"/trials") && parent(p+"/legacy",0700);
}
inline bool old_shape(const string &dir,bool partial=false){
    std::vector<string> list;
    struct stat root{};
    if(probe(dir,&root)!=Kind::directory ||
       ((root.st_mode&07777)!=0700 && (root.st_mode&07777)!=0710 && (root.st_mode&07777)!=0711) ||
       !names(dir,list,3)||(!partial && list.size()!=3))return false;
    for(const auto &k:list){
        if(k!="kv"&&k!="sys"&&k!="slots")return false;
        struct stat leaf{};
        if(probe(dir+"/"+k,&leaf)!=Kind::directory || leaf.st_uid!=root.st_uid ||
           (leaf.st_mode&0700)!=0700 || (leaf.st_mode&07002)!=0)return false;
    }
    return true;
}
// The application created these files in an inaccessible directory on #54.
// Before allowing FTP metadata queries, seal the payloads through owned fds.
// A foreign file, link or unexpected object leaves the directory private.
inline bool cache_file(const string &name,bool sys);
inline bool seal_payloads(const string &dir,const struct stat &owner,
                          unsigned part,void (*report)(unsigned,const char *,int)) {
#if defined(O_NOFOLLOW) && defined(O_DIRECTORY)
    const auto fail=[&](const char *why,int code=0){report(part,why,code);return false;};
    std::vector<string> entries;
    if(!names(dir,entries,4096))return fail("payload_list",errno);
    const bool slots=dir.size()>=6 && dir.compare(dir.size()-6,6,"/slots")==0;
    for(const auto &name:entries){
        if(slots){
            if(name.size()!=41 || (name.compare(0,5,"a244-") && name.compare(0,5,"qw13-")) ||
               !hex(name.substr(5,32),32) || name.substr(37)!=".bin")return fail("slot_name");
        }else if(!cache_file(name,false))return fail("cache_name");
        const auto path=dir+"/"+name;
        const int fd=open_read(path);
        if(fd<0)return fail("payload_open",errno);
        const auto stop=[&](const char *why,int code=0){
            ::close(fd);
            return fail(why,code);
        };
        struct stat st{};
        if(::fstat(fd,&st)!=0)return stop("payload_stat",errno);
        if(!S_ISREG(st.st_mode))return stop("payload_type");
        if(!single_file(path,st))return stop(st.st_nlink?"payload_links":"payload_link_unknown");
        if(st.st_uid!=owner.st_uid)return stop("payload_owner");
        if((st.st_mode&07600)!=0600)return stop("payload_mode");
        if((st.st_mode&07777)!=0600){
            if(::fchmod(fd,0600)!=0)return stop("payload_seal",errno);
            if(::fstat(fd,&st)!=0)return stop("payload_restat",errno);
            if((st.st_mode&07777)!=0600)return stop("payload_unsealed");
        }
        if(::close(fd)!=0)return fail("payload_close",errno);
    }
    return true;
#else
    (void)dir;(void)owner;(void)part;(void)report;
    return false;
#endif
}
// An interrupted mkdir can leave any subset of the three directories.
// Only move the directory as a unit. Unknown children still block migration.
inline bool move_profile(const string &src,const string &dst){
    if(probe(dst)!=Kind::missing)return false;
    if(!old_shape(src)){
        // A partial profile has weaker structural evidence. Require the
        // same owner as the destination parent before moving it intact.
        struct stat old{},parent_dir{};
        const auto slash=dst.rfind('/');
        if(slash==string::npos || probe(src,&old)!=Kind::directory ||
           probe(dst.substr(0,slash),&parent_dir)!=Kind::directory ||
           old.st_uid!=parent_dir.st_uid || !old_shape(src,true))return false;
    }
    // A profile is moved as a unit. A stopped boot can resume from either name.
    return std::rename(src.c_str(),dst.c_str())==0 && probe(dst)==Kind::directory;
}
inline bool resolve(const string &base,const string &id,bool temporary,string &path){
    if(!hex(id,64)||!layout(base))return false;
    const auto p=profiles(base);
    if(temporary){
        path=p+"/trials/"+id;
        return probe(path)==Kind::missing; // caller also requires exclusive mkdir
    }
    path=p+"/saved/"+id;
    const string old=base+"/mix244-"+id, legacy=p+"/legacy/"+id;
    const auto a=probe(old), b=probe(legacy), c=probe(path);
    if(c==Kind::directory)return a==Kind::missing && b==Kind::missing;
    if(c!=Kind::missing)return false;
    if(a==Kind::missing && b==Kind::missing)return true;
    if(a==Kind::directory && b==Kind::missing)return move_profile(old,path);
    if(b==Kind::directory && a==Kind::missing)return move_profile(legacy,path);
    return false; // never merge two slot histories
}

inline bool backup(const string &n){
    if(n=="app-args.txt.v11-ok"||n=="env.txt.v11-ok"||
       n=="app-args.txt.v12-before"||n=="app-args.txt.v12-boot")return true;
    const string start="app-args.txt.before-disk-cache-";
    return n.size()==start.size()+12 && n.compare(0,start.size(),start)==0 &&
           hex(n.substr(start.size(),8),8) && n.substr(start.size()+8)==".bak";
}
inline bool archive_file(const string &from,const string &to,bool rotate){
    if(probe(from)!=Kind::regular)return false;
    const auto target=probe(to);
    return (target==Kind::missing||(rotate && target==Kind::regular)) &&
           std::rename(from.c_str(),to.c_str())==0;
}
// The live log paths remain stable. The existing one-generation policy
// applies only to rotated diagnostics, never to settings or backups.
inline void logs(const string &base){
    if(!parent(base+"/logs",0755))return;
    for(const string n:{"app.log.previous","llama.log.previous","quant-v22.tsv.previous","importance-v22.bin.previous"})
        archive_file(base+"/"+n,base+"/logs/"+n,true);
}

inline bool digits(const string &s){
    return !s.empty() && s.size()<=20 && s.find_first_not_of("0123456789")==string::npos;
}
inline bool cache_file(const string &name,bool sys){
    const auto dot=name.find('.');
    if(dot==string::npos)return false;
    const auto stem=name.substr(0,dot), ext=name.substr(dot);
    if(sys){
        return stem.size()==37 && stem.compare(0,4,"sys_")==0 && stem[20]=='_' &&
            hex(stem.substr(4,16),16) && hex(stem.substr(21),16) &&
            (ext==".seq"||ext==".dft.seq"||ext==".hdr"||ext==".spec");
    }
    if(name=="ps5lm_ckpt_manifest.bin"||name=="ps5lm_ckpt_manifest.bin.previous")return true;
    const string prefix="ps5lm_ckpt_";
    if(stem.compare(0,prefix.size(),prefix)!=0)return false;
    const auto id=stem.substr(prefix.size());
    if(id.compare(0,4,"v11_")==0)return digits(id.substr(4)) && ext==".chk";
    if(digits(id))return ext==".bin"||ext==".seq"||ext==".dft.seq"||ext==".chk";
    const auto pos=id.find('_');
    if(pos==string::npos||!digits(id.substr(0,pos)))return false;
    const auto tail=id.substr(pos);
    if(tail=="_dft")return ext==".seq";
    if(ext!=".bin")return false;
    if(tail=="_idx"||tail=="_recr")return true;
    for(const string k:{"_attn_","_chk_","_idx_"})
        if(tail.compare(0,k.size(),k)==0 && digits(tail.substr(k.size())))return true;
    return false;
}
// Only the outgoing signed session gets a marker, immediately before LoadExec.
// The marker is an empty directory, private to the title. No stored path is read.
inline string leaving(const string &base,const string &dir,const string &expected){
    const string prefix=profiles(base)+"/trials/";
    if(!hex(expected,128)||dir.compare(0,prefix.size(),prefix)!=0||
       !hex(dir.substr(prefix.size()),64)||!old_shape(dir))return {};
    const string marker=dir+"/return-"+expected;
    return ::mkdir(marker.c_str(),0700)==0 ? marker : string{};
}
inline bool reap(const string &dir,const string &expected){
    const string marker="return-"+expected;
    std::vector<string> parts,files;
    struct stat owner{},seal{};
    if(probe(dir,&owner)!=Kind::directory || (owner.st_mode&07777)!=0711 ||
       probe(dir+"/"+marker,&seal)!=Kind::directory || seal.st_uid!=owner.st_uid ||
       (seal.st_mode&0777)!=0700 || !names(dir,parts,4))return false;
    // Preflight the entire profile before changing anything. Never unlink
    // a saved slot, an unfinished write, an unknown entry or a nested tree.
    for(const auto &k:parts){
        if(k!=marker&&k!="slots"&&k!="sys"&&k!="kv")return false;
        const string leaf=dir+"/"+k;
        std::vector<string> items;
        struct stat st{};
        if(probe(leaf,&st)!=Kind::directory || st.st_uid!=owner.st_uid ||
           (st.st_mode&07777)!=(k==marker||k=="sys" ? 0700 : 0755) ||
           !names(leaf,items,(k==marker||k=="slots")?0:512))return false;
        for(const auto &n:items){
            struct stat file{};
            if(!cache_file(n,k=="sys") || probe(leaf+"/"+n,&file)!=Kind::regular ||
               file.st_uid!=owner.st_uid)return false;
            files.push_back(leaf+"/"+n);
        }
    }
    // Removing the empty slots directory first also fences late slot saves.
    for(const auto &k:parts)
        if(k=="slots" && ::rmdir((dir+"/slots").c_str())!=0)return false;
    for(const auto &f:files)if(::unlink(f.c_str())!=0)return false;
    for(const auto &k:parts)
        if((k=="kv"||k=="sys") && ::rmdir((dir+"/"+k).c_str())!=0)return false;
    return ::rmdir((dir+"/"+marker).c_str())==0 && ::rmdir(dir.c_str())==0;
}
struct Report { unsigned moved=0,backups=0,cleaned=0,kept=0; };
inline Report ready(const string &base,const string &active,const string &expected){
    Report r;
    if(base!="/data/PS5LM" || !hex(expected,128)||!layout(base))return r;
    const auto p=profiles(base);
    std::vector<string> roots;
    if(names(base,roots,1024)){
        for(const auto &name:roots){
            const auto from=base+"/"+name;
            if(name.compare(0,7,"mix244-")==0 && hex(name.substr(7),64)){
                const auto id=name.substr(7);
                if(from!=active && probe(p+"/saved/"+id)==Kind::missing &&
                   move_profile(from,p+"/legacy/"+id))++r.moved;
                else ++r.kept;
            }else if(backup(name)){
                if(parent(base+"/backups",0700) && archive_file(from,base+"/backups/"+name,false))
                    ++r.backups;
                else ++r.kept;
            }
        }
    }
    std::vector<string> dirs;
    if(names(p+"/trials",dirs,1024)){
        for(const auto &name:dirs){
            const string path=p+"/trials/"+name;
            if(!hex(name,64)||path==active)continue;
            if(reap(path,expected))++r.cleaned;
            else ++r.kept;
        }
    }
    return r;
}
}
