// SPDX-License-Identifier: MIT
#include "ps5lm-identity232.hpp"
#include <fstream>
#include <chrono>
#include <thread>
#include <cassert>
struct Hash {
    uint64_t v=7;
    void update(const void*p,size_t n){
        auto q=static_cast<const uint8_t*>(p);
        while(n--)v=v*1099511628211ULL^*q++;
    }
    uint64_t checksum(){return v;}
};
int main(){
 using namespace identity232;
 std::vector<Part> f{{"m1",1,0},{"m2",2,1},{"m3",3,0}};
 timespec epoch[2]={{0,0},{0,0}};
 for(auto &p:f)std::ofstream(p.path)<<std::string(block*3+17,'a');
 auto ask=[&](const char*label,bool full=false){
  Hash h;auto r=identify(f,"index",1,full,h);
  printf("%s %s ok%d trusted%d hashed%lu saved%d reused%lu bytes%lu\n",label,r.reason,r.ok,r.trusted,r.hashed,r.stored,r.reused,r.bytes);
  const std::string name(label);
  if(name=="hit")assert(r.hashed==0 && r.reused==3 && r.bytes==0);
  if(name.find("zero")!=std::string::npos)assert(!r.trusted && !r.stored && r.hashed==3);
  if(name=="force_full")assert(r.hashed==3);
  if(name=="same_size_inode_mtime")assert(r.hashed==1);
  return h.checksum();};
 auto m=ask("initial");assert(m==ask("hit"));
 assert(!utimensat(AT_FDCWD,"m2",epoch,0));
 assert(m==ask("one_zero"));assert(!std::ifstream("index"));
 for(auto &p:f)assert(!utimensat(AT_FDCWD,p.path.c_str(),epoch,0));
 assert(m==ask("all_zero"));assert(m==ask("zero_repeat"));
 for(auto &p:f)std::ofstream(p.path)<<std::string(block*3+17,'a');
 auto fresh=ask("new_metadata");
 struct stat st{};assert(!stat("m2",&st));
 timespec keep[2]={st.st_atim,st.st_mtim};
 std::this_thread::sleep_for(std::chrono::milliseconds(20));
 std::ofstream("m2")<<'b'<<std::string(block*3+16,'a');
 assert(!utimensat(AT_FDCWD,"m2",keep,0));
 auto fast=ask("same_size_inode_mtime"), full=ask("force_full",true);
 printf("same_fast_as_before=%d same_fast_as_full=%d\n",fast==fresh,fast==full);
 assert(fast!=fresh && fast==full);
}
