// Optional labels and feature-source guards, never a filename allowlist.
inline void identify(Module &m){
    static const std::map<std::string,std::string> known={
        {"ae9cbf090cf87d4f43ff785626710b5197baea2167ae5554963cc84ec8d54f7d","Anti-Loop"},
        {"ef65ec7e1c07e13704793b5284ae9a2ba6ac1ab7cf436dcf58757be3d206b439","FreeHand F16"},
        {"135fa675f82ff8399207c94bcb3a746ab24ae8f6b3cc8e1de078b9d8031179f7","Pi Step 070"},
        {"0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5","AtomicChat Q4-K-Mixed"},
        {"96ba1d58a15300b1afc61ae077dbf3c1cf9b922a06f9a9fd6e5e356d20b81aa9","Agent-Merge IQ4_NL"},
        {"18db7074ff30abf8fb570951147e35c1d0729f440940ed18184817b2edc03871","Agent-Merge Q2_KX"},
        {"df2d819aee92d0d92019915e726a922d5c150e88b95cd524b43fc7df08538c9e","Agent-Merge BF16"},
        {"89282031f49476e02d004559fad160a18e222f79d3306cf66e3f1818ba25ac7e","dymoo A Q8_0"},
        {"a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d","AgentionAI Agent Q4_K_M"},
        {"61d0cf4f264877d999c2963fc27a428859efa9906ffe0530d4a76c7d27219155","dymoo B Q8_0"},
        {"f4ac4e9746960dbdbd56f9b82ef8a1cd71014499ce3c40c82c3a526e00e89892","dymoo B BF16"}
    };
    const auto it=known.find(m.sha);
    if(it==known.end())return;
    m.label=it->second;
    m.control=m.draft&&m.label=="AtomicChat Q4-K-Mixed";
    if(m.label.rfind("dymoo B ",0)==0)m.reason="hc_mean";
}
