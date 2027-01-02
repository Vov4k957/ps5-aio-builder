// Optional labels and feature-source guards, never a filename allowlist.
inline void identify(Module &m){
    static const std::map<std::string,std::string> known={
        {"b361a8ea4df5234a3b541c0a8bfb1d06d3eaa841a3626636dd01457a91859971","Swift Agent Q8_0"},
        {"cc86fd8e54e0a78c94175f039d3041d6bf24d1231dfd63e096be020b975122ab","Swift Agent BF16"},
        {"52713f1f176c4a798cc247c814bf9afa846a784b86defc6fc169c82abe3a2c74","Fable-5 F16"},
        {"70c26f37db6e2a805cb5bb157fd9be3991ca9b552079c6b06c427f247031d1ba","omkardamame v1 Q8_0"},
        {"24713fd93fced3ea0be7fba0c74248e603ecbbd795534b17d1b4ed5c794cdf92","omkardamame v1 BF16"},
        {"bb4f3dca9eb4046969259c534c09188c0ac728c0ba0f286d1de0e7671e865f48","omkardamame v3 Q8_0"},
        {"644708e0a3ebfac5b88d521e2dae4a73dd53759efde58a8be3090c82eb4fba9a","omkardamame v3 BF16"},
        {"a3c0311e68a1a957204fee56809eab4423f57744d6b03d39e3a0b4c2a3823452","Swift Max v3 dense F16"},
        {"09f24bef58f8f4d2ff0cd05c576ff717e1cbede775f1bd6b04a7784f16ec2f72","SuperLogic RadixArk Q4_0"},
        {"a03cca1d7211e663fd032689fe8c128c7d7e8cb47f19632747875fa75cee0cac","gufo RadixArk Q4_K_M"},
        {"f06ee2892f8fb7c7124eb8487c1c36a7739dce41fb295cc6e29f3fe4941b7d5b","gufo RadixArk BF16"},
        {"63ab0927ffc83b768888c481a9a30bef86b0f8fc4b9208e43cc41e1b11881dbd","incoai Q4_K_M"},
        {"275a01f4bf0cccdbe0b39e37e47cc6b936e55d5fe0206abb354c5f122df8bdf6","incoai Q6_K"},
        {"3e70d2780128a34add6a43692abc4e9dd2bf40bccfdd60b9d603cdd7b23eb21a","incoai Q8_0"},
        {"59a5c86a342791a2ab796b52332ebe2ce51326ae1353d6dc623a97886bb46fc3","incoai BF16"},
        {"6c72bd524ebab43719881f074359635ee6430755586d72db1cff8cd26647e7a7","dymoo A BF16"},
        {"ae9cbf090cf87d4f43ff785626710b5197baea2167ae5554963cc84ec8d54f7d","Anti-Loop"},
        {"ef65ec7e1c07e13704793b5284ae9a2ba6ac1ab7cf436dcf58757be3d206b439","FreeHand F16"},
        {"135fa675f82ff8399207c94bcb3a746ab24ae8f6b3cc8e1de078b9d8031179f7","Pi Step 070"},
        {"0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5","AtomicChat Q4-K-Mixed"},
        {"96ba1d58a15300b1afc61ae077dbf3c1cf9b922a06f9a9fd6e5e356d20b81aa9","Agent-Merge IQ4_NL"},
        {"18db7074ff30abf8fb570951147e35c1d0729f440940ed18184817b2edc03871","Agent-Merge Q2_KX"},
        {"df2d819aee92d0d92019915e726a922d5c150e88b95cd524b43fc7df08538c9e","Agent-Merge BF16"},
        {"89282031f49476e02d004559fad160a18e222f79d3306cf66e3f1818ba25ac7e","dymoo A Q8_0"},
        {agention_q4km_sha,"AgentionAI Agent Q4_K_M"},
        {pi_xhigh_sha,"Pi XHigh"},
        {"61d0cf4f264877d999c2963fc27a428859efa9906ffe0530d4a76c7d27219155","dymoo B Q8_0"},
        {"f4ac4e9746960dbdbd56f9b82ef8a1cd71014499ce3c40c82c3a526e00e89892","dymoo B BF16"}
    };
    if(!m.pack_id)return;
    const auto it=known.find(m.id);
    if(it==known.end())return;
    m.label=it->second;
    m.control=m.draft&&m.label=="AtomicChat Q4-K-Mixed";
    if(!m.draft)return;
    if(m.label.rfind("dymoo B ",0)==0)m.tap="hc_mean";
    else if(m.control||m.label.rfind("dymoo A ",0)==0||m.label.rfind("incoai ",0)==0||
            m.label.rfind("gufo ",0)==0||m.label.rfind("SuperLogic ",0)==0)m.tap="attn_mix";
    if(!m.tap.empty())m.origin="package";
}
