// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <array>
#include <cstdio>
#include <string>
#include <cstdint>
#include <vector>
#include <mutex>
#include <set>
#include <utility>
namespace ltrial {
struct Weight {const char* file; uint64_t bytes; const char* sha512;};
#include "weights.inc"
struct Entry {int code;bool split;int quarters[3];};
inline constexpr Entry cases[]={
 {1,false,{0,0,0}}, {2,true,{0,0,0}},
 {3,false,{1,0,0}}, {4,false,{2,0,0}}, {5,false,{4,0,0}},
 {6,true,{0,1,0}}, {7,true,{0,2,0}}, {8,true,{0,4,0}},
 {9,false,{0,0,1}}, {10,false,{0,0,2}}, {11,false,{0,0,4}},
 // Exploratory pairwise trials only after the single-adapter quality gate.
 {12,true,{1,1,0}}, {13,false,{1,0,1}}, {14,true,{0,1,1}}, {15,true,{1,1,1}}
};
inline const Entry* find(unsigned code){
 for(const auto &c:cases)if(unsigned(c.code)==code)return &c;
 return nullptr;
}
inline std::string path(int i){return std::string("/data/PS5LM/loras-test1/")+weights[i].file;}
using Check=bool(*)(std::FILE*,const Weight&);
struct Trial{
 const Entry *test=nullptr;
 std::string id,root;
 Check check=nullptr;
 bool bind(unsigned which,const std::string& owner,const std::string& run,Check checker){
  auto*c=find(which);
  if(test||!c||!checker||owner.size()!=32||owner.find_first_not_of("0123456789abcdef")!=std::string::npos||
      run.empty()||run.size()>20||run.find_first_not_of("0123456789")!=std::string::npos)return false;
  test=c;check=checker;
  id="L1-"+std::to_string(which)+"-"+owner+"-"+run;
  for(int i=0;i<3;i++)if(c->quarters[i])id+=":"+std::to_string(i)+"="+std::to_string(c->quarters[i])+"@"+weights[i].sha512;
  root="/data/PS5LM/lt1-"+owner+"-"+run+"-"+std::to_string(which);
  return true;
 }
 template<class P> bool prepare(P&p) const{
  if(!test)return true;
  if(!check||!p.slot_park_path.empty()||p.n_parallel!=1||!p.lora_adapters.empty()||p.lora_init_without_apply)return false;
  if(!p.cache_disk_dir.empty())p.cache_disk_dir=root+"/kv/";
  if(!p.sys_cache_dir.empty())p.sys_cache_dir=root+"/sys/";
  if(!p.slot_save_path.empty())p.slot_save_path=root+"/slots/";
  for(int i=0;i<3;i++)if(test->quarters[i])
   p.lora_adapters.push_back({path(i),test->quarters[i]*0.25f,"","",nullptr});
  return true;
 }
 template<class List> bool valid(const List&v) const{
  if(!test)return v.empty();
  size_t j=0;
  for(int i=0;i<3;i++)if(test->quarters[i]){
   if(j>=v.size()||!v[j].ptr||v[j].path!=path(i)||v[j].scale!=test->quarters[i]*0.25f)return false;
   ++j;
  }
  return j==v.size();
 }
 template<class L> bool same(const L&a,const L&b) const{
  if(!valid(a)||!valid(b))return false;
  for(size_t i=0;i<a.size();i++)if(a[i].ptr!=b[i].ptr)return false;
  return true;
 }
 template<class Loader> auto load(const std::string&p,Loader init)const->decltype(init((std::FILE*)nullptr)){
  if(!test||!check)return nullptr;
  for(int i=0;i<3;i++)if(test->quarters[i] && p==path(i)){
   auto*f=std::fopen(p.c_str(),"rb"); if(!f)return nullptr;
   auto *obj=check(f,weights[i])?init(f):nullptr;
   std::fclose(f);return obj;
  }
  return nullptr;
 }
};
// Set once before the model thread is created. No runtime setter.
inline Trial trial;
#include "draft.inc"
inline bool split(){return trial.test&&trial.test->split;}
}
