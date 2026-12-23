"""Streamed Swift PLE. Keep the token/KV indexing and the GGUF unchanged."""
from pathlib import Path
from lora.overlay import sub

here = Path(__file__).resolve().parent


def model_h(s):
    # The graph has a const llama_model&. The cache belongs to its loader, not
    # to the graph: recreating a graph must not discard the warm table.
    anchor = 'struct ggml_tensor * per_layer_tok_embd   = nullptr;'
    return '#include "ps5lm-ple244.hpp"\n' + sub(
        s, anchor, anchor + '\n    mutable ple244::Cache ple_cache244;')


def models_h(s):
    start = s.index('ggml_tensor * build_inp_ple(')
    end = s.index(');', start)
    if s[start:end].split('(')[1].split() != ['const', 'llama_memory_hybrid_idx_context', '*', 'mctx_hyb']:
        raise ValueError('review Qwen PLE graph interface')
    return s[:end] + ', llm_graph_input_mem_hybrid * hybrid_input244' + s[end:]


def graph(s):
    s = sub(s, 'ple_emb = build_inp_ple(mctx_hyb);',
            'ple_emb = build_inp_ple(mctx_hyb, inp);')
    start = s.index('ggml_tensor * llama_model_qwen4exp::graph::build_inp_ple(')
    end = s.index(') {', start)
    if s[start:end].split('(')[1].split() != ['const', 'llama_memory_hybrid_idx_context', '*', 'mctx_hyb']:
        raise ValueError('review Qwen PLE input order')
    s = s[:end] + ', llm_graph_input_mem_hybrid * hybrid_input244' + s[end:]
    s = sub(s, 'std::vector<llama_read_req> table_reqs;', '''std::vector<llama_read_req> table_reqs;
    std::vector<ple244::Miss> misses244;
    llm_graph_input_ptr hybrid244;''')
    # Never move an arbitrary input. Only take ownership if the actual hybrid
    # input passed by this graph is still the adjacent one. The pointee stays
    # at its original address, including the graph's borrowed inp reference.
    s = sub(s, 'table = ple_inp->table_rows;', '''table = ple_inp->table_rows;
            if (file==1 && n_tokens>=32 &&
                (ps5lm22::is("PS5LM_ROWS236","mask") || ps5lm22::is("PS5LM_ROWS236","keep-mask")) &&
                model.per_layer_tok_embd->nb[1]==ple244::swift_width &&
                model.per_layer_tok_embd->ne[1]==int64_t(ple244::swift_rows) &&
                !res->inputs.empty() && res->inputs.back().get()==hybrid_input244) {
                ple_inp->hybrid244 = std::move(res->inputs.back());
                res->inputs.pop_back();
            }''')
    # Reuse updates BOTH memory contexts even if either rejects the new graph.
    s = sub(s, 'return rows->ne[0] == (int64_t) model.hparams.ple_n_heads * params.ubatch.n_tokens;',
            '''const bool ok244 = !hybrid244 || hybrid244->can_reuse(params);
        return ok244 && rows->ne[0] == (int64_t) model.hparams.ple_n_heads * params.ubatch.n_tokens;''')
    start = s.index('        GGML_ASSERT(ggml_nbytes(table_rows) == idx.size()*row_size);',
                    s.index('void llm_graph_input_qwen4exp_ple::set_input('))
    end = s.index('        ggml_backend_tensor_set(table_rows, table_data.data(), 0, table_data.size());', start)
    old = s[start:end]
    for anchor in ('static ple_row_cache g_ple_cache;', 'block236::Rows rows236;',
                   'rows236.restore(table_data.data(),row_size);',
                   'model.read_ranges(table_reqs.data(), table_reqs.size());'):
        if old.count(anchor) != 1:
            raise ValueError('review streamed PLE path: ' + anchor)
    return '#include "ps5lm-block2.h"\n' + s[:start] + (here/'ple-rows.inc').read_text() + s[end:]
