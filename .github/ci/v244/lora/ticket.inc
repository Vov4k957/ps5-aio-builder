    // W carries a split flag and one byte per content ID in catalog order.
    // The signed base includes the catalog digest, not a filesystem path.
    std::string weights=original;
    if(op!='b'){
        const size_t at=profile11::choices24().size()*2;
        if(slots.size()<at+3||slots.compare(at,2,".W")!=0)return false;
        weights=slots.substr(at+2);
        if(!ltrial::valid(weights)||(op=='c'&&weights[0]>='2'))return false;
        slots.resize(at);
    }
    Map m,u;
