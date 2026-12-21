// The DFlash2 menu channel carries one draft ID. Skip the DFlash loader and
// selector for a DSpine2 inventory entry. The target alone verifies proposals.
struct common_speculative_impl_dsp244 final : common_speculative_impl {
    llama_context *ctx;
    int minimum;
    explicit common_speculative_impl_dsp244(const common_params_speculative &p,uint32_t count)
        : common_speculative_impl(COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2,count,std::min<int>(7,p.draft.n_max)),
          ctx(p.draft.ctx_tgt),minimum(p.draft.n_min) {
        if(count!=1||!ctx||n_max<1||minimum>n_max||p.draft.ctx_dft||p.has_synth()||
           !llama_dsp244_start(ctx,p.draft.mparams.path.c_str()))throw std::runtime_error("DSpine2 initialization failed");
    }
    void begin(llama_seq_id,const llama_tokens &) override {} // prefill taps already available
    bool process(const common_batch &) override {return true;}
    void clear_state(llama_seq_id) override {llama_dsp244_boundary(ctx,-1);}
    void accept(llama_seq_id,uint16_t kept,bool other) override {
        auto &v=ltrial::spine_stats;
        if(!other&&v.pending>0&&kept<=v.pending){
            ++v.commits;v.kept+=kept;
            if(!kept)++v.first;
            else if(kept==v.pending)++v.full;
            else ++v.partial;
        }else ++v.failed;
        v.pending=0;
        llama_dsp244_boundary(ctx,other?-1:int(kept));
    }
    void draft(common_speculative_draft_params_vec &dp) override {
        auto &a=dp.at(0);
        if(!a.drafting||!a.result||!a.result->empty())return;
        // Deterministic draft + sample-and-match. Never claim a rejection distribution.
        if(a.result_q)a.result_q->clear();
        const int n=a.n_max<0?n_max:std::min<int>(a.n_max,n_max);
        if(n<minimum||n<=0)return;
        llama_token proposed[7];
        int k=llama_dsp244_propose(ctx,a.pos0,a.id_last,n,proposed);
        auto &v=ltrial::spine_stats;
        if(k>0&&k>=minimum){
            if(a.read2312&&!*a.read2312)*a.read2312=k;
            a.result->assign(proposed,proposed+k);
            ++v.rounds;v.offered+=k;v.pending=k;
        }else ++v.skips;
    }
};
