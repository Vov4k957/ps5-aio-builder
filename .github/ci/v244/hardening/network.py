"""Same-origin title, including the tools-off case. See cobanov/PS5LM PR 175."""
from edit import once


def http(s):
    # Always enforce Host on the unkeyed LAN listener. Link and Desktop use
    # native HTTP with the console address, without browser Origin headers.
    s = once(s, '''    if (!addr_is_loopback(req.local_addr)) {
        return true;
    }
    const std::string host = req.get_header_value("Host");
    const std::string name = host_name(host);''', '''    if (req.get_header_value_count("Host") != 1 ||
        req.get_header_value_count("Origin") > 1) return false;
    const std::string host = req.get_header_value("Host");
    const std::string name = host_name(host);
    if (name.empty()) return false;
    if (!addr_is_loopback(req.local_addr)) {
        // Numeric addresses, single-label hosts, mDNS and private LAN names.
        // Do not infer trust from a public DNS suffix.
        auto local = name;
        if (local.back()=='.') local.pop_back();
        if (local.empty()) return false;
        if (local.find_first_not_of("0123456789.")==std::string::npos ||
            (host.front()=='[' && local.find(':')!=std::string::npos) ||
            local.find('.')==std::string::npos) return true;
        for (const std::string suffix : {".local",".localhost",".lan",".home.arpa",".localdomain",".internal",".home"}) {
            if (local.size()>suffix.size() && local.compare(local.size()-suffix.size(),suffix.size(),suffix)==0)
                return true;
        }
    }''')
    # Keep only the four immutable options alive with the HTTP handler.
    s = once(s,'srv->set_pre_routing_handler([&params, managed_by_router,',
             '''struct Cors244 {
        std::string cors_origins, cors_methods, cors_headers;
        bool cors_credentials;
    };
    const Cors244 cors244{params.cors_origins,params.cors_methods,params.cors_headers,params.cors_credentials};
    srv->set_pre_routing_handler([params=cors244, managed_by_router,''')
    a = '            res.set_header("Access-Control-Allow-Origin", params.cors_origins);'
    s = once(s, a, '''            if (params.cors_origins.find(',')==std::string::npos) {
                res.set_header("Access-Control-Allow-Origin", params.cors_origins);
            } else {
                const auto origin244=req.get_header_value("Origin");
                for (const auto &item244 : string_split<std::string>(params.cors_origins,',')) {
                    if (!origin244.empty() && origin244==string_strip(item244)) {
                        res.set_header("Access-Control-Allow-Origin",origin244);
                        break;
                    }
                }
                res.set_header("Vary","Origin");
            }''')
    # Apply the same decision to preflight and normal requests.
    i = s.index('        // If this is OPTIONS request')
    j = s.index('        if (!request_origin_is_allowed(',i)
    k = s.index('\n        }',j)+len('\n        }')
    return s[:i]+s[j:k]+'\n'+s[i:j].rstrip()+s[k:]
