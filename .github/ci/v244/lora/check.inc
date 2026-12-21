inline bool verify_lora1(std::FILE*f,const ltrial::Weight&w){
 if(!f||std::fseek(f,0,SEEK_SET)!=0)return false;
 crypto_sha512_ctx ctx;crypto_sha512_init(&ctx);
 std::vector<uint8_t> block(65536);
 uint64_t left=w.bytes;
 while(left){
  size_t n=size_t(left>block.size()?block.size():left);
  if(std::fread(block.data(),1,n,f)!=n)return false;
  crypto_sha512_update(&ctx,block.data(),n);left-=n;
 }
 if(std::fgetc(f)!=EOF||std::ferror(f)||std::fseek(f,0,SEEK_SET)!=0)return false;
 uint8_t bytes[64];crypto_sha512_final(&ctx,bytes);
 const char*d="0123456789abcdef";
 for(int i=0;i<64;i++)if(w.sha512[i*2]!=d[bytes[i]>>4]||w.sha512[i*2+1]!=d[bytes[i]&15])return false;
 return true;
}
inline bool start_lora1(unsigned test,const std::string& owner,const std::string& run){
 if(!test)return true;
 if(!ltrial::trial.bind(test,owner,run,verify_lora1))return false;
 const auto base=ltrial::trial.root;
 // No reuse, even if a stale directory survived a power failure.
 for(auto path:{base,base+"/kv",base+"/sys",base+"/slots"})
  if(::mkdir(path.c_str(),0700)!=0)return false;
 return true;
}

inline bool bind244(const ltrial::Extra &x){
 if(x.draft){
    auto path=x.path();
    auto *f=std::fopen(path.c_str(),"rb");
    if(!f)return false;
    char magic[4]{};
    const bool valid=std::fread(magic,1,4,f)==4 && std::memcmp(magic,"GGUF",4)==0 &&
        verify_lora1(f,{path.c_str(),x.bytes,x.sha.c_str()});
    std::fclose(f);
    if(!valid)return false;
 }
 ltrial::extra=x;
 ltrial::trial.id+=":a="+std::to_string(x.mode)+":d="+std::to_string(x.draft)+":"+x.sha;
 return true;
}
