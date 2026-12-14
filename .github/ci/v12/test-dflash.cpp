// SPDX-License-Identifier: MIT
// Exercise the production compatibility gate and capture mode with the
// metadata of the Qwen4-35B-A3B Q2 and DFlash2 Q4-K-Mixed GGUFs.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>

enum { LLM_ARCH_QWEN4EXP = 1, LLM_ARCH_DFLASH };
enum llama_dflash_variant { LLAMA_DFLASH_VARIANT_NONE, LLAMA_DFLASH_VARIANT_DFLASH2 };
enum llama_layer_input { LLAMA_LAYER_INPUT_DEFAULT, LLAMA_LAYER_INPUT_ATTN_MIX };
struct HParams {
    int n_layer_all, n_layer_nextn, n_embd, n_expert;
    int n_layer() const { return n_layer_all - n_layer_nextn; }
};
struct llama_model {
    int arch;
    HParams hparams;
    int window;
};
struct llama_context {
    llama_model target{LLM_ARCH_QWEN4EXP, {41, 1, 2048, 256}, 0};
    const llama_model & get_model() const { return target; }
    llama_layer_input selected = LLAMA_LAYER_INPUT_DEFAULT;
    void set_embeddings_layer_inp(uint32_t lid, llama_layer_input mode) {
        assert(lid < uint32_t(target.hparams.n_layer()));
        selected = mode;
    }
};
#include "capture12.inc"

static int llama_model_n_layer(const llama_model *m) {return m->hparams.n_layer();}
static int llama_model_n_layer_nextn(const llama_model *m) {return m->hparams.n_layer_nextn;}
static int llama_model_n_embd(const llama_model *m) {return m->hparams.n_embd;}
static int llama_model_n_swa(const llama_model *m) {return m->window;}
static int32_t tap_ids[] = {20,24,28,32,36};
static uint32_t n_taps = 5;
static const int32_t * llama_model_target_layer_ids(const llama_model *) {return n_taps ? tap_ids : nullptr;}
static uint32_t llama_model_target_layer_ids_n(const llama_model *) {return n_taps;}
#define SRV_INF(...) ((void) std::printf(__VA_ARGS__))
#define SRV_ERR(...) ((void) 0)

static bool check(const llama_model *model_tgt, const llama_model *model_dft, bool paired=true) {
    auto paired12 = [paired] {return paired;};
    #include "guard12.inc"
    return true;
}
int main() {
    llama_context ctx;
    auto &t = ctx.target;
    llama_model d{LLM_ARCH_DFLASH,{5,0,2048,0},2048};
    assert(check(&t,&d));
    for (auto id:tap_ids) {
        llama_set_embeddings_layer_inp_for_draft(&ctx,id,LLAMA_DFLASH_VARIANT_DFLASH2);
        assert(ctx.selected==LLAMA_LAYER_INPUT_ATTN_MIX);
        llama_set_embeddings_layer_inp_for_draft(&ctx,id,LLAMA_DFLASH_VARIANT_NONE);
        assert(ctx.selected==LLAMA_LAYER_INPUT_DEFAULT);
    }
    t.hparams = {40,0,2048,256};
    assert(check(&t,&d));
    t.hparams.n_layer_all = 48;
    assert(!check(&t,&d));
    llama_set_embeddings_layer_inp_for_draft(&ctx,20,LLAMA_DFLASH_VARIANT_DFLASH2);
    assert(ctx.selected==LLAMA_LAYER_INPUT_DEFAULT);
    t.hparams.n_layer_all = 40;
    assert(!check(&t,&d,false));
    tap_ids[0] = 19;
    assert(!check(&t,&d));
    tap_ids[0] = 20;
    n_taps = 0;
    assert(!check(&t,&d));
    n_taps = 5;
    d.window = 1024;
    assert(!check(&t,&d));
    d.window = 2048;
    d.hparams.n_embd = 1024;
    assert(!check(&t,&d));
    puts("Qwen4 40-layer trunk, optional NextN, mixed inputs and DFlash2 guards passed");
}
