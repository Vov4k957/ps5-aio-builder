#!/usr/bin/env bash
set -euo pipefail
code="$(cd "$(dirname "$0")" && pwd)"
lib="$(realpath "$2/bin")"
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared "$code/codec.c" -I"$1/ggml/include" -L"$lib" -Wl,-rpath,"$lib" -lggml-base -o "$code/libswiftcodec.so"
