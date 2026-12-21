"""DSpine2. Extend the existing signed catalog and the target in the same patch."""
from pathlib import Path
from lora.overlay import sub,include
here=Path(__file__).resolve().parent

def after(s,a,b):
    return sub(s,a,a+'\n'+b)

def graph(s):
    s=after(s,'ggml_tensor * cur = attn_mix.cur;',r'''        if(ltrial::trial.spine){
            const int idx=(il>=20&&il<=36&&il%4==0)?(il-20)/4:il==34?5:il==38?6:-1;
            if(idx>=0){res->dsp_mix[idx]=cur;ggml_set_output(cur);}
        }''')
    s=after(s,'cb(score, "indexer_score", il);',r'''    if(ltrial::trial.spine&&il>=23&&il<=39&&(il-23)%4==0&&n_tokens<=8){
        res->dsp_scores[(il-23)/4]=score;
        res->dsp_pool=inp_kpool->pool_idxs;
        ggml_set_output(score);ggml_set_output(res->dsp_pool);
    }''')
    # Long prefill never retains a score matrix. Target-only decode fills the first missing row.
    anchor='res->t_embd = cur;'
    i=s.index(anchor,s.index('ggml_tensor * cur = attn_mix.cur;'))+len(anchor)
    return s[:i]+'\n    if(ltrial::trial.spine)ggml_set_output(cur);'+s[i:]

def reset(s):
    a='    std::fill(t_layer_inp.begin(), t_layer_inp.end(), nullptr);'
    return after(s,a,'''    for(auto &x:dsp_mix)x=nullptr;
    for(auto &x:dsp_scores)x=nullptr;
    dsp_pool=nullptr;''')

def result(s):
    return after(s,'std::vector<ggml_tensor *> t_layer_inp;', '''    ggml_tensor *dsp_mix[7]{}, *dsp_scores[5]{}, *dsp_pool=nullptr;''')

def kv(s):
    return sub(s,'    struct kv_layer {','    friend struct dsp244::Engine;\n    struct kv_layer {').replace(
        '#pragma once','#pragma once\nnamespace dsp244 {struct Engine;}',1)

def context_h(s):
    return sub(s,'struct llama_context {','''namespace dsp244 {struct Engine;}
struct llama_context {
    std::shared_ptr<dsp244::Engine> dsp244_state;''').replace('#pragma once','#pragma once\n#include <memory>',1)

def api(s):
    return after(s,'LLAMA_API bool llama_model_is_qwen4_35b_a3b(const struct llama_model * model);','''
    LLAMA_API bool llama_dsp244_start(struct llama_context *ctx,const char *path);
    LLAMA_API void llama_dsp244_boundary(struct llama_context *ctx,int kept);
    LLAMA_API int llama_dsp244_propose(struct llama_context *ctx,int pos,llama_token anchor,int limit,llama_token *out);''')

def context(s):
    s=after(s,'llama_context::~llama_context() {','    dsp244_state.reset();')
    a='int llama_context::decode(const llama_batch_ext & batch_inp) {'
    s=sub(s,a,'#include "dsp244-engine.inc"\n#include "dsp244-api.inc"\n\n'+a)
    return after(s,'const auto * res = process_ubatch(ubatch, ctx_type_to_graph_type(cparams.ctx_type), mctx.get(), status);',
        '        if(dsp244_state)dsp244_state->capture(ubatch,res);')

def spec(s):
    a='struct common_speculative_impl_draft_simple : public common_speculative_impl {'
    s=sub(include(s),a,(here/'spec.inc').read_text()+'\n'+a)
    s=sub(s,'add_config_if_enabled(COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2,  params.draft.ctx_dft != nullptr);',
        'add_config_if_enabled(COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2, ltrial::trial.spine || params.draft.ctx_dft != nullptr);')
    a='common_speculative_type type_model = COMMON_SPECULATIVE_TYPE_NONE;'
    return sub(s,a,'''if(ltrial::trial.spine){
                    if(config.type!=COMMON_SPECULATIVE_TYPE_DRAFT_DFLASH2)throw std::runtime_error("wrong draft mode");
                    impls.push_back(std::make_unique<common_speculative_impl_dsp244>(config.params,n_seq));
                    break;
                }
                '''+a)

def server(s):
    # Do not create an ordinary llama draft context for a DSpine file.
    a='params_dft.lora_adapters.clear();'
    b='params_base.speculative.draft.ctx_dft = ctx_dft;'
    s=after(s,a,'''                if(ltrial::trial.spine){
                    if(!has_draft||!llama_model_is_qwen4_35b_a3b(model_tgt)||
                       params_base.speculative.draft.mparams.path!=ltrial::draft(ltrial::selected))return false;
                    params_base.speculative.draft.ctx_tgt=ctx_tgt;
                    params_base.speculative.draft.ctx_dft=nullptr;
                }else{''')
    s=after(s,b,'                }')
    a='if(!ctx_tgt || (params_base.speculative.has_dft() && (!ctx_dft ||'
    s=sub(s,a,'if(!ctx_tgt || (ltrial::trial.spine && !spec) || (!ltrial::trial.spine && params_base.speculative.has_dft() && (!ctx_dft ||')
    s=sub(s,'if(ctx_dft)files232.push_back({params_base.speculative.draft.mparams.path,3,0});',
        'if(ctx_dft||ltrial::trial.spine)files232.push_back({params_base.speculative.draft.mparams.path,3,0});')
    s=sub(s,'if(!ltrial::trial.draft_sha.empty()){','''if(ltrial::trial.spine){
                ps5lm13::log("dsp244 sha=%s engine=tencent-b8 mode=match",ltrial::trial.draft_sha.c_str());
            }else if(!ltrial::trial.draft_sha.empty()){''')
    s=after(s,'ltrial::speed.reset(task.id);','        if(ltrial::trial.spine)llama_dsp244_boundary(ctx_tgt,-1);')
    s=sub(s,'const bool verifying13=paired12() && batch.slot_batched',
          'const bool verifying13=(paired12()||ltrial::trial.spine) && batch.slot_batched')
    s=sub(s,'const int max2313=dflash2313?common_speculative_n_max(spec.get()):0;',
          'const int max2313=(dflash2313||(ltrial::trial.spine&&spec))?common_speculative_n_max(spec.get()):0;')
    s=sub(s,'slot.wanted2313=dflash2313?params_base.speculative.draft.n_max:0;',
          'slot.wanted2313=ltrial::trial.spine?max2313:(dflash2313?params_base.speculative.draft.n_max:0);')
    return sub(s,'bool use_spec_rejection() const {','''bool use_spec_rejection() const {
        if(ltrial::trial.spine)return false;''')

