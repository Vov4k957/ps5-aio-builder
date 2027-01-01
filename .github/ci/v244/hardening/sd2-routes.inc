    if(!managed && ctx_http.port==8081 && sd2::bus.enabled){
        ctx_http.get("/sd2/status",ex_wrapper([](const server_http_req&){
            auto res=std::make_unique<server_http_res>();
            res->headers["Cache-Control"]="no-store";
            res->data=sd2::bus.status().dump();
            if(res->data.size()>8192){res->data="{}";res->status=503;}
            return res;
        }));
        for(std::string op:{"preview","arm","confirm","restore"}){
            ctx_http.post("/sd2/"+op,ex_wrapper([op](const server_http_req& req){
                auto res=std::make_unique<server_http_res>();
                res->status=sd2::bus.submit(op,req.body);
                res->data="{}";return res;
            }));
        }
    }
