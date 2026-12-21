// Called on the server decode thread, after the target scheduler owns its buffers.
bool llama_dsp244_start(llama_context *ctx,const char *path){
    try{
        if(!ctx||!path||!ltrial::trial.spine||ltrial::draft(ltrial::selected)!=path)return false;
        ctx->dsp244_state=std::make_shared<dsp244::Engine>(ctx,path);
        LLAMA_LOG_INFO("DSpine2 b8 loaded. QSA=23,27,31,35,39 GDN=34,38\n");
        return true;
    }catch(const std::exception &e){
        LLAMA_LOG_ERROR("DSpine2 unavailable: %s\n",e.what());return false;
    }
}
void llama_dsp244_boundary(llama_context *ctx,int kept){
    if(!ctx||!ctx->dsp244_state)return;
    auto &d=*ctx->dsp244_state;
    if(kept<0){d.reset();return;}
    d.commit(kept);
}
int llama_dsp244_propose(llama_context *ctx,int pos,llama_token anchor,int limit,llama_token *out){
    if(!ctx||!out||!ctx->dsp244_state||limit<1||limit>7)return 0;
    auto &d=*ctx->dsp244_state;
    if(d.disabled){++ltrial::spine_stats.failed;return 0;}
    try{
        const int64_t before=ggml_time_us();
        ctx->synchronize();
        const auto r=d.draft(pos,anchor,limit);
        ltrial::spine_stats.us+=ggml_time_us()-before;
        std::copy(r.begin(),r.end(),out);
        const unsigned calls=d.rounds+d.skips;
        if(calls<=3||calls%32==0)LLAMA_LOG_INFO("dsp244 pos=%d n=%d us=%lld rounds=%u skipped=%u\n",
            pos,int(r.size()),(long long)(ggml_time_us()-before),d.rounds,d.skips);
        return int(r.size());
    }catch(const std::exception &e){
        // No proposals have been handed to the sampler. Target state was only read.
        d.reset();d.disabled=true;++ltrial::spine_stats.failed;
        LLAMA_LOG_ERROR("DSpine2 disabled for this run, using target only: %s\n",e.what());
        return 0;
    }
}
