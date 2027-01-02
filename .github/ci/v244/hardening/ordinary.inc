template<class H> Result identify(const std::vector<Part>& parts,H& combined,Report report,
                                  Early<H>* early,const std::string& root){
    Result s;
    if(parts.empty() || parts.size()>limit)return s;
    const auto start=clock_us();
    const auto id=marker(root);
    s.marked=!id.empty();
    if(!Launch68<H>::scan_root.empty() &&
       (root!=Launch68<H>::scan_root || id!=Launch68<H>::scan_id)){
        s.reason="package_changed";return s;
    }
    const auto *before=early && !early->launch.before.empty()?&early->launch.before:nullptr;
    if(before && before->size()!=parts.size()){s.reason="active_set_changed";return s;}
    const U pre[]={0x5053354449520001ULL,H::active_mode_tag(),U(parts.size()),U(id.size())};
    combined.update(pre,sizeof pre);
    if(s.marked)combined.update(id.data(),id.size());
    for(size_t i=0;i<parts.size();++i){
        const auto& part=parts[i];
        Row r{};
        if(!member(part,root) || !inspect<H>(part,r,report,true)){
            s.reason="stat";return s;
        }
        if(before && !same((*before)[i],r)){s.reason="changed_during_load";return s;}
        if(!reliable(r) || !clock_ok(r))s.trusted=false;
        const U token[]={r.role,r.index,r.path,r.bytes,r.inode,r.seconds,r.nanos,r.changed,r.change_ns};
        combined.update(token,sizeof token);
    }
    if(marker(root)!=id){s.reason="package_changed";return s;}
    s.meta_us=clock_us()-start;
    s.reason="direct_metadata";s.ok=true;
    return s;
}
