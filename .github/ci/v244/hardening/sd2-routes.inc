    if(!managed && ctx_http.port==8081 && sd2::bus.enabled){
        ctx_http.get("/sd2/status",ex_wrapper([](const server_http_req& req){
            auto res=std::make_unique<server_http_res>();
            res->headers["Cache-Control"]="no-store";
            std::string read;
            for(const auto& header:req.headers){
                auto name=header.first;
                for(auto& c:name)if(c>='A' && c<='Z')c=char(c+32);
                if(name=="x-ps5lm-read")read=header.second;
            }
            auto sid=sd2::session_digest(req.headers);
            sd2::J row;
            res->status=sd2::bus.snapshot6(read,sid,row);
            res->data=res->status==200?row.dump():"{}";
            if(res->data.size()>65536){res->data="{}";res->status=503;}
            return res;
        }));
        for(std::string op:{"kv-save","kv-release","kv-abort","preview","arm","web","klein","confirm","restore"}){
            ctx_http.post("/sd2/"+op,ex_wrapper([op](const server_http_req& req){
                auto res=std::make_unique<server_http_res>();
                res->status=sd2::bus.submit(op,req.body,sd2::session_digest(req.headers));
                res->data="{}";return res;
            }));
        }
    }
