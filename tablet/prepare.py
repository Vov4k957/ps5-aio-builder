#!/usr/bin/env python3
"""Apply a small, checked overlay to clean llama.cpp b13494 sources."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "sources.json").read_text())
HEX = Path("ggml/src/ggml-hexagon")


def verified(path, oid):
    data = path.read_bytes()
    if path.is_symlink() or hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != oid:
        raise ValueError(f"Unexpected git blob: {path}")
    return data.decode("utf-8")


def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError(f"Source anchor missing or ambiguous: {before!r}")
    return src.replace(before, after)


def server(src):
    src = once(src, '#include "server-context.h"',
               '#include "server-context.h"\n#include "tablet-prefix.h"')
    src = once(src, 'struct server_slot {', '''struct server_slot {
    int tablet_mark = -1;''')
    # Clear also on task restart after preemption, even when reuse isn't possible.
    for anchor in ('        spec_is_replay = false;\n\n        last_nl_pos',
                   '                        int n_past = 0;\n\n                        // empty prompt'):
        pad = anchor[:len(anchor) - len(anchor.lstrip())]
        member = 'slot.' if 'n_past' in anchor else ''
        src = once(src, anchor, pad + member + 'tablet_mark = -1;\n' + anchor)
    anchor = '                            {\n                                // erase any checkpoints with pos_max > pos_next, or that cover tokens not shared with the new prompt'
    src = once(src, anchor, '''                            // n_prefix is the match before get_reuse(), n_past is the actual restore.
                            if (tablet_prefix::enabled()) {
                                const bool eligible =
                                    params_base.n_parallel == 1 && params_base.n_ctx_checkpoints > 0 &&
                                    slot.task->type == SERVER_TASK_TYPE_COMPLETION &&
                                    slot.task->params.cache_prompt && !slot.task->is_stateless() &&
                                    slot.task->params.n_cache_reuse == 0 && !is_enc_dec &&
                                    !input_tokens.has_mtmd && slot.task->n_tokens_shared == 0 &&
                                    !slot.shares_cells && slot.alora_invocation_start < 0 &&
                                    !slot.ctx_dft && slot.can_split() &&
                                    (ctx_tgt_seq_rm_type == COMMON_CONTEXT_SEQ_RM_TYPE_FULL ||
                                     ctx_tgt_seq_rm_type == COMMON_CONTEXT_SEQ_RM_TYPE_RS);
                                slot.tablet_mark = tablet_prefix::boundary(
                                    eligible, n_prefix, n_past, slot.task->n_tokens());
                            }

''' + anchor)
    anchor = '                        // break at the last user message, or at user messages at least min step past the last checkpoint'
    src = once(src, anchor, '''                        if (do_checkpoint && tablet_prefix::reached(slot.tablet_mark, slot.prompt.n_tokens())) {
                            break;
                        }

''' + anchor)
    anchor = '                    const bool is_last_user_message = n_tokens_start == last_user_pos;'
    src = once(src, anchor, anchor + '''
                    const bool is_tablet_mark = n_tokens_cur > 0 &&
                        tablet_prefix::reached(slot.tablet_mark, n_tokens_start);''')
    src = once(src, 'if (!is_user_start && !near_prompt_end) {',
               'if (!is_user_start && !near_prompt_end && !is_tablet_mark) {')
    src = once(src, 'is_last_user_message || near_prompt_end ||',
               'is_last_user_message || near_prompt_end || is_tablet_mark ||')
    anchor = '                        create_checkpoint(slot, n_tokens_cur, pos_min, pos_max);'
    return once(src, anchor, anchor + '''
                        if (is_tablet_mark) {
                            SLT_INF(slot, "tablet-prefix checkpoint at %d\\n", slot.tablet_mark);
                            slot.tablet_mark = -1;
                        }''')


def marker(kind):
    # A registered device or an allocated buffer alone does not count as DSP work.
    return '''{
            static const bool first_response = [] {
                std::fprintf(stderr, "tablet-htp: %s batch acknowledged\\n");
                return true;
            }();
            (void) first_response;
        }''' % kind


def fast(src):
    src = '#include <cstdio>\n' + src
    # The fork looks for a configuration in a shared adb directory. The private
    # package sets LIBHTP_DIR. Don't accept external tuning files or global paths.
    src = once(src, 'std::filesystem::path cfg_dir("/data/local/tmp");',
               'std::filesystem::path cfg_dir(htp_lib_dir());')
    src = once(src, 'bool cfg_loaded = hexagoncfg_instance.load(cfg_filename);',
               'const bool cfg_loaded = false; // Compile-time profile, no cfg I/O.')
    # Keep errors and allocation warnings on stderr. No fork AP logs in logcat.
    for buf in ['s_ggmlhexagon_log_internal_buf', 's_log_buf']:
        src = once(src, '            __android_log_print(ANDROID_LOG_INFO, "ggml-hexagon", "%s\\n", ' + buf + ');',
                   '            // Terminal diagnostics only.')
    src = once(src, '            if (GGML_LOG_LEVEL_ERROR == level || GGML_LOG_LEVEL_CONT == level) {\n'
               '                printf("%s\\n", s_log_buf);',
               '''            if (GGML_LOG_LEVEL_ERROR == level || GGML_LOG_LEVEL_CONT == level ||
                strstr(s_log_buf, "ion pool exhausted") || strstr(s_log_buf, "rpc mempool: ")) {
                std::fprintf(stderr, "%s\\n", s_log_buf);''')
    src = once(src, 'ggmlhexagon_set_runtime_path(cfg_dir.string());',
               'if (!cfg_dir.empty()) ggmlhexagon_set_runtime_path(cfg_dir.string());')
    src = once(src, 'opt_mm_select = g_hexagon_appcfg.mm_select;',
               '''g_hexagon_appcfg.mm_select = 2;  // FP16 HMX, like the comparison runner
    opt_mm_select = g_hexagon_appcfg.mm_select;''')
    # No probing the fork's 4 GiB allocations on a phone/tablet. Refuse an
    # undersized pool rather than trying the 2 GiB allocation for 4B weights.
    src = once(src, '{ 4032, 3968, 3840, 3072, 2048 }', '{ 3072 }')
    src = once(src, '{ 3830, 3072, 2048 }', '{ 3072 }')
    src = once(src, '    t_p9 = t_p9_post - t_p9_pre;',
               '    if (hexagon_error == AEE_SUCCESS && n_ops > 0) ' +
               marker('fastrpc') + '\n    t_p9 = t_p9_post - t_p9_pre;')
    return src


def prepare(root, fork):
    h = root / HEX
    server_file = root / "tools/server/server-context.cpp"
    edits = {server_file: server(verified(server_file, PINS["server"]))}
    queue = verified(h / "ggml-hexagon.cpp", PINS["queue"])
    cm = verified(h / "CMakeLists.txt", PINS["cmake"])
    drv = h / "htp-drv.cpp"
    fallback = '        GGML_LOG_INFO("ggml-hex: rpcmem_alloc2 not found, falling back to rpcmem_alloc\\n");'
    edits[drv] = '#include <climits>\n' + once(verified(drv, PINS["driver"]), fallback,
        '''        if (size > static_cast<size_t>(INT_MAX)) {
            GGML_LOG_ERROR("tablet-htp: rpcmem_alloc2 unavailable, refusing oversized legacy allocation (%zu bytes)\\n", size);
            return nullptr;
        }
''' + fallback)
    if fork:
        # Keep the fork's matching AP solver, DSP ABI, kernels and scratch layouts.
        # Do not overlay any other part of llama.cpp or run fork build scripts.
        for path, oid in PINS["overlay"].items():
            edits[h / path] = verified(fork / HEX / path, oid)
        name = h / "ggml-hexagon-fastrpc.cpp"
        edits[name] = fast(edits[name])
        cm = edits[h / "CMakeLists.txt"]
    else:
        anchor = '        this->batch_rsp_seq = rsp.seq;'
        edits[h / "ggml-hexagon.cpp"] = '#include <cstdio>\n' + once(
            queue, anchor, anchor + '\n        if (rsp.status == HTP_STATUS_OK && rsp.n_ops > 0) ' + marker('queue'))
    # Both toolchains can build multiple DSP generations. Ship only v79.
    cm, n = re.subn(r'(?m)^[ \t]*build_htp_skel(?:_mempool)?\(v(?:73|75|81|85)\)\n', '', cm)
    if n != (7 if fork else 4) or cm.count('build_htp_skel(v79)') != 1 or \
            cm.count('build_htp_skel_mempool(v79)') != int(bool(fork)):
        raise ValueError("Unexpected DSP target list")
    edits[h / "CMakeLists.txt"] = cm
    for path, body in edits.items():
        path.write_text(body)
    shutil.copyfile(HERE / "tablet-prefix.h", server_file.with_name("tablet-prefix.h"))
    print(f"Prepared {len(edits)} checked sources, mode={'fastrpc' if fork else 'queue'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--fork", type=Path)
    args = parser.parse_args()
    prepare(args.base, args.fork)
