// Called after middleware and before the route handler or request logging.
namespace sd2 {
inline bool decode(const string& encoded,string& out){
    constexpr char prefix[]="data:image/png;base64,";
    const size_t first=sizeof(prefix)-1;
    if(encoded.compare(0,first,prefix) || encoded.size()<=first ||
       (encoded.size()-first)%4 || encoded.size()-first>16u*1024*1024)return false;
    static const string alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    unsigned bits=0,n=0,pad=0;
    for(size_t i=first;i<encoded.size();++i){
        if(encoded[i]=='='){if(++pad>2)return false;continue;}
        auto d=alphabet.find(encoded[i]);if(pad || d==string::npos)return false;
        bits=bits*64+unsigned(d);n+=6;
        if(n>=8){n-=8;out.push_back(char(bits>>n));bits&=(1u<<n)-1;}
    }
    return !bits && n==pad*2 && out.size()<=12u*1024*1024 &&
           out.compare(0,8,"\x89PNG\r\n\x1a\n",8)==0;
}
inline int authorize(const string& token,const string& body,Scope& scope){
    if(!grammar(token))return 403;
    {
        Bus::Guard lock(bus.mu);
        if(bus.phase!="confirmed" || !bus.verify)return 423;
        if(!bus.verify(token))return 403;
    }
    string png;
    auto j=J::parse(body,nullptr,false);
    if(!j.is_object() || !j.contains("messages") || !j["messages"].is_array() ||
       j["stream"]!=true || (j.contains("n") && j["n"]!=1))return 400;
    for(auto& row:j["messages"]){
        if(!row.is_object())return 400;
        if(!row["content"].is_array())continue;
        for(auto& part:row["content"]){
            if(!part.is_object())return 400;
            if(part["type"]!="image_url")continue;
            if(!png.empty() || !part["image_url"].is_object())return 400;
            auto& url=part["image_url"]["url"];
            if(!url.is_string() || !decode(url.get_ref<const string&>(),png))return 400;
        }
    }
    if(png.empty())return 400;
    int code=bus.reserve(token,body,png);
    scope.signed_call=code==0;return code;
}
template<class Req> int pre(const Req& r){
    const auto& p=r.path;
    bool control=p.rfind("/sd2/",0)==0;
    const auto proof=r.get_header_value_count("X-PS5LM-SD2-Proof");
    if((control || proof || bus.blocked()) && (r.target!=p || r.has_header("Upgrade")))return 423;
    if(r.has_header("X-PS5LM-Read") && (p!="/sd2/status" || r.method!="GET" ||
       r.get_header_value_count("X-PS5LM-Read")!=1 || r.has_header("Cookie") ||
       r.get_header_value("X-PS5LM-Read").size()>512))return 400;
    if(proof>1 || r.get_header_value_count("X-PS5LM-Session")>1)return 400;
    if(control || proof){
        if(r.has_header("Transfer-Encoding") || r.has_header("Content-Encoding") ||
           r.has_header("Origin") || r.has_header("Expect"))return 400;
        if(r.method=="POST"){
            auto n=r.get_header_value("Content-Length");
            if(r.get_header_value_count("Content-Length")!=1 || n.empty() || n[0]=='0' ||
               n.find_first_not_of("0123456789")!=string::npos)return 400;
            if(control && (n.size()>4 || (n.size()==4 && n>"1531")))return 413;
            if(r.get_header_value_count("Content-Type")!=1 ||
               r.get_header_value("Content-Type")!=(control?"text/plain":"application/json"))return 400;
        }else if(r.method!="GET" || p!="/sd2/status" || proof)return 400;
    }
    return bus.route(r.method,p,r.has_header("Upgrade"),proof!=0);
}
} // namespace sd2
