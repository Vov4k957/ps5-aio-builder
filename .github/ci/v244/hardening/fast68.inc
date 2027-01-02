// A weak or unavailable install generation may only reuse same-process KV.
inline U local_generation(){
    static const U id=[](){
        std::random_device rd;
        return (U(rd())<<32)^U(rd())^clock_us();
    }();
    return id;
}

// Immutable title membership and stat observations only. No background reader.
template<class H> struct Launch68 {
    static inline std::string scan_root,scan_id;
    static void reset(const std::string& root,const std::string& id){
        scan_root=root;scan_id=id;
    }
    std::vector<Row> before;
    bool prepare(const std::vector<Part>& parts,const std::string& root){
        if(scan_root!=root || marker(root)!=scan_id || parts.empty())return false;
        before.resize(parts.size());
        for(size_t i=0;i<parts.size();++i)
            if(!member(parts[i],root) || !inspect<H>(parts[i],before[i]))return false;
        return true;
    }
};
template<class H> struct Early { Launch68<H> launch; U installation=0; };
