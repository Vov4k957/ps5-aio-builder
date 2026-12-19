// S24 carries one index per menu/UI entry. Use the same ordered table at both ends.
// Bind schema, UI, original snapshot and current state to the signed challenge.
inline std::string full24(Map m,const Map &ui){
    m.insert(ui.begin(),ui.end());
    m.emplace("#schema",digest(profile11::choices24()));
    return digest(m);
}
struct Packet {
    std::string run,nonce,owner,step;
    U stamp=0,index=0,seconds=0;
    Map values,ui;
    char op=0;
};
inline bool parse(const std::string &wire,const Map &base,const Map &ui,U now,Packet &out,
                  const uint8_t *key=public_key15){
    if(wire.size()>limit || wire.size()<220 ||
       wire.find_first_not_of("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_.,|=-")!=std::string::npos)return false;
    std::array<std::string,9> f;
    size_t i=0;
    for(size_t j=0;j<8;++j){
        auto at=wire.find('|',i);
        if(at==std::string::npos||at==i)return false;
        f[j]=wire.substr(i,at-i);i=at+1;
    }
    f[8]=wire.substr(i);
    U run=0,stamp=0,index=0,sec=0;
    if(f[0]!="S24"||!number(f[1],run)||!run||!hex(f[2],32)||!number(f[3],stamp)||
       stamp<run||now<stamp||now-stamp>challenge||!hex(f[4],128)||!hex(f[5],32)||
       !number(f[6],index)||!hex(f[8],128)||!profile11::valid_ui24(ui))return false;
    const auto digit=[](char c){return c<='9'?c-'0':c-'a'+10;};
    uint8_t signature[64];
    for(size_t j=0;j<64;j++)signature[j]=uint8_t(digit(f[8][2*j])*16+digit(f[8][2*j+1]));
    if(crypto_ed25519_check(signature,key,reinterpret_cast<const uint8_t*>(wire.data()),i-1)!=0||
       f[4]!=full24(base,ui))return false;
    const char op=f[7][0];
    const auto at=f[7].find('.');
    if(at==std::string::npos||!number(f[7].substr(1,at-1),sec)||
       sec>(~U(0)-now)/second|| (op!='t'&&op!='c'&&op!='r'&&op!='b')||
       (op=='b')!=(index==0)||(op=='t'||op=='r')!=(sec!=0))return false;
    auto slots=f[7].substr(at+1);
    Map m,u;
    if(op=='b'){
        if(slots!="-")return false;
        m=base;u=ui;
    }else{
        const auto &list=profile11::choices24();
        if(!hex(slots,list.size()*2))return false;
        size_t pos=0;
        for(const auto &[k,v]:list){
            const unsigned id=digit(slots[pos])*16+digit(slots[pos+1]);pos+=2;
            std::istringstream input(v);std::string value;
            for(unsigned n=0;n<=id;++n)if(!(input>>value))return false;
            (k.front()=='@'?u:m).emplace(k,value);
        }
        if(!profile11::valid_menu(m)||!profile11::valid_ui24(u))return false;
    }
    out={f[1],f[2],f[5],f[6],stamp,index,sec,std::move(m),std::move(u),op};
    return true;
}
