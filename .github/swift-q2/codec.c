/* Compile against the pinned llama.cpp ggml-base. All buffers are provided
 * by numpy in whole rows. ggml_quantize_chunk takes one expert at a time. */
#include <ggml.h>
#include <stdint.h>
#include <stddef.h>

int unpack_rows(int type, const void *in, float *out, int64_t rows, int64_t cols) {
    const struct ggml_type_traits *tr = ggml_get_type_traits(type);
    if (!tr || !tr->to_float || cols % tr->blck_size) return -1;
    const size_t stride = ggml_row_size(type, cols);
    if (!ggml_validate_row_data(type, in, rows*stride)) return -2;
    for (int64_t r=0; r<rows; r++)
        tr->to_float((const uint8_t *)in+r*stride, out+r*cols, cols);
    return 0;
}
int pack_rows(int type, const float *in, void *out, int64_t rows, int64_t cols, const float *weights) {
    const size_t bytes = rows*ggml_row_size(type, cols);
    if (ggml_quantize_chunk(type,in,out,0,rows,cols,weights)!=bytes) return -1;
    return ggml_validate_row_data(type,out,bytes) ? 0 : -2;
}

#include <gguf.h>
int tensor_count(const char *file) {
    struct gguf_init_params p = {.no_alloc=true, .ctx=NULL};
    struct gguf_context *ctx=gguf_init_from_file(file, p);
    if (!ctx) return -1;
    int n=(int) gguf_get_n_tensors(ctx);
    gguf_free(ctx);
    return n;
}
