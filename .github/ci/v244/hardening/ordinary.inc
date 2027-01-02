    // Ordinary starts: never consult, populate or repair a content index.
    // Keep both independent inspections from the former warm path. A missing
    // install generation disqualifies cross-process KV reuse in identity22.
    if(!full){
        s.reason="sample_id";
        if(packaged){
            if(!std::all_of(parts.begin(),parts.end(),[&](const Part&p){return member(p,root);})||
               (!Launch68<H>::scan_root.empty()&&
                (Launch68<H>::scan_root!=root||Launch68<H>::scan_id!=id))){
                s.reason="package_changed";return s;
            }
        }
        const U pre[]={0x50533553414d5001ULL,mode,U(now.size()),U(id.size())};
        combined.update(pre,sizeof pre);
        if(!id.empty())combined.update(id.data(),id.size());
        for(size_t i=0;i<now.size();++i){
            const auto &r=now[i];
            Row end{};
            if(!inspect<H>(parts[i],end,report,true)||!same(r,end)){
                s.reason="changed_during_sample";return s;
            }
            const U token[]={r.role,r.index,r.path,r.bytes,r.inode,r.seconds,
                             r.nanos,r.changed,r.change_ns,r.sample244};
            combined.update(token,sizeof token);
        }
        if(packaged&&id!=marker(root)){s.reason="package_changed";return s;}
        s.meta_us=clock_us()-t;
        s.ok=true;
        return s;
    }
