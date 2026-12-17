"""Extend the earlier harnesses, keeping the extracted production code intact."""
from pathlib import Path
import sys
ci=Path(sys.argv[1]).parent
def extend(v,path,name,pairs):
    src=(ci/v/path).read_text()
    for a,b in pairs:
        assert src.count(a)==1,a
        src=src.replace(a,b)
    Path(name).write_text(src)
extend("v19","cache.cpp","cache.cpp",[
    ("struct server_prompt_cache {","struct server_prompt_cache {\n    int selected20=-1,system22=0;\n    uint64_t system_bytes22=0;"),
    ("int main(){","""int main(){
    {Case c;c.cache.system22=9740;c.cache.system_bytes22=40ULL<<20;
     c.add(68348,12432,1,9740);
     assert(c.run() && c.t.loads==2 && c.d.loads==2 && c.prompt.n_tokens()==9740);}
    {Case c;c.cache.system22=9740;c.cache.system_bytes22=40ULL<<20;
     auto &s=c.add(68348,12432,1,9740);
     s.disk_size_tgt=640ULL<<20;
     c.failed();assert(!c.t.loads && !c.d.loads);}
    {Case c;c.cache.system22=9740;c.cache.system_bytes22=40ULL<<20;
     c.add(68348,12432,1,12428);
     assert(c.run() && c.prompt.n_tokens()==12428);}
""")])
extend("v20","rotation.cpp","rotation.cpp",[
    ("    for (bool user:", """    for(int state:{-1,1}){
        Points p;
        auto tail=point(12428);
        tail->ssd11->early22=true;tail->ssd11->state=state;
        p.push_back(point(9740,false,true));p.push_back(tail);
        for(int i=1;i<=27;i++){
            p.push_back(point(12428+i*2048,true));
            trim(p,16,12428+i*2048);
            assert(p.size()<=16);
        }
        assert(has(p,9740) && has(p,12428)==(state==1));
        assert(has(p,12428+27*2048)&&has(p,12428+26*2048));
    }
    for (bool user:""")])
extend("v12","test-profile.cpp","profile.cpp",[
    ('assert(envs==Lines({"LLAMA_STREAM_ROWS=1","LLAMA_STREAM_TOK_EMBD=1"}));','''assert(envs.size()==11);
    for(auto line:{"LLAMA_STREAM_ROWS=1","LLAMA_STREAM_TOK_EMBD=1","LLAMA_GATE_INP_QUANT=q8_0","PS5LM_QUANT=stats",
        "PS5LM_HINTS=abba","PS5LM_BUDGET=default","PS5LM_SHADOW=off","PS5LM_KPOOL=off","PS5LM_SEED=random"})
        assert(std::find(envs.begin(),envs.end(),line)!=envs.end());
    auto old=base;
    for(int i=count-9;i<count;i++) old.erase(entries[i].key);
    old["--moe-cache-mib"]="7168";
    std::ofstream(state)<<nlohmann::json{{"version",1},{"confirmed",old}};
    auto migrated=boot();
    assert(!migrated.recovered && migrated.active.at("--moe-cache-mib")=="7168");
    auto change22=migrated.page();
    change22.apply("LLAMA_GATE_INP_QUANT","f16");change22.apply("PS5LM_QUANT","sample");
    assert(migrated.stage(change22));
    assert(boot().active.at("PS5LM_QUANT")=="sample");
    assert(boot().active==migrated.active);
    assert(p.commit());''')])
