    unsigned trial1=0;
    ltrial::Extra extra244;
    const auto extra1=slots.find(".L");
    if(extra1!=std::string::npos){
        if(extra1!=140 || (op!='t' && op!='r'))return false;
        auto suffix=slots.substr(extra1+2);
        slots.resize(extra1);
        auto take244=[&](U& v){
            auto at=suffix.find('.');
            auto value=suffix.substr(0,at);
            suffix=at==std::string::npos?std::string{}:suffix.substr(at+1);
            return !value.empty() && number(value,v) && std::to_string(v)==value;
        };
        U code=0,mode=0,draft=0,bytes=0;
        if(suffix.empty() || suffix.back()=='.' || !take244(code) || code>15 ||
           !ltrial::find(unsigned(code)))return false;
        trial1=unsigned(code);
        if(!suffix.empty()){
            if(!take244(mode)||mode!=0)return false;
            extra244.mode=unsigned(mode);
            if(!suffix.empty()){
                if(mode || !take244(draft)||draft<1||draft>3||!take244(bytes)||
                   bytes<1024*1024||bytes>1024ULL*1024*1024||!hex(suffix,128))return false;
                extra244.draft=unsigned(draft);extra244.bytes=bytes;extra244.sha=suffix;
            }
        }
    }
    Map m,u;
