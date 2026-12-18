#!/usr/bin/env bash
# Optional Linux host replay from the patched llama.cpp directory.
# Isolate the Qwen grammar. Don't link any GPU, vocabulary, server or model.
set -eu -o pipefail
ci=$(cd "$(dirname "$0")" && pwd)
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
python3 - "$d" "$ci" <<'PY'
from pathlib import Path
import sys
out,ci=map(Path,sys.argv[1:])
s=Path("common/chat.cpp").read_text()
i=s.index('{',s.index('static common_chat_params_init_fn common_chat_template_detect_params_init(const std::string & src) {'))
(out/'chat.cpp').write_text(s[:i]+'{return common_chat_params_init_qwen3_coder;'+s[s.index('\n}',i):])
s=Path("tools/server/server-task.cpp").read_text()
body=s[s.index("task_result_state::task_result_state("):s.index("// result_prompt_progress")]
assert "task_result_state::update_chat_msg(" in body
(out/'server-final.cpp').write_text((ci/'parser.cpp').read_text()+'\n'+body)
PY
sources=("$d"/{chat,server-final}.cpp common/{common,log,sampling,json,trie,chat-peg-parser,chat-auto-parser-helpers,chat-auto-parser-generator,chat-diff-analyzer,chat-tts-norm,json-schema-to-grammar,json-schema,unicode,peg-parser}.cpp
         common/parsers/{parsers,qwen3-coder}.cpp common/jinja/{caps,lexer,parser,runtime,value,string}.cpp src/{unicode,unicode-data}.cpp)
i=0
for src in "${sources[@]}";do
    g++ -std=c++17 -w -ffunction-sections -fdata-sections -I. -Icommon -Itools/mtmd -Iggml/include -Iggml/src -Iinclude -Isrc -Ivendor -Itools/server -Ivendor/cpp-httplib -c "$src" -o "$d/$i.o"
    i=$((i+1))
done
# These symbols must never run in a no-vocabulary fixture. Trap rather than
# fabricate results for model or legacy template methods.
for sym in ggml_abort llama_chat_apply_template llama_model_chat_template llama_model_get_vocab llama_model_meta_arr_n llama_model_meta_arr_str llama_token_to_piece llama_tokenize llama_vocab_{bos,eos,get_add_bos,get_add_eos,get_attr,get_text,n_tokens};do
    echo "void $sym(){__builtin_trap();}"
done > "$d/traps.c"
gcc -c "$d/traps.c" -o "$d/traps.o"
g++ -Wl,--gc-sections "$d"/*.o -o "$d/replay"
"$d/replay" models/templates/Qwen3.5-4B.jinja
