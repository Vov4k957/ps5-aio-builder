#!/usr/bin/env bash
# Host tests. The fake processes never load a model, contact Android or bind a port.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror -O2 test-prefix.cpp -o "$tmp/check"
TABLET_PREFIX=1 "$tmp/check" enabled
TABLET_PREFIX=0 "$tmp/check"
TABLET_PREFIX=10 "$tmp/check"
bash -n build.sh
bash -n run.sh
python3 -m py_compile prepare.py package.py
python3 - <<'PY'
from prepare import once, verified, PINS, HERE
for f in [lambda: once("twice twice", "twice", "X"), lambda: once("", "a", "b"),
          lambda: verified(HERE/"run.sh", PINS["server"])]:
    try:
        f()
    except ValueError:
        continue
    raise AssertionError("patch drift not detected")
PY
export HOME="$tmp/home" PATH="$tmp/mock:$PATH"
mkdir -p "$HOME/bin" "$tmp/mock"
printf 'fake' > "$HOME/q35-4b.gguf"
printf '#!/bin/bash\nexit "$BUSY"\n' > "$tmp/mock/pgrep"
cat > "$tmp/mock/awk" <<'AWK'
#!/bin/bash
echo "$RAM"
AWK
cat > "$HOME/bin/llama-cli" <<'MOCK'
#!/bin/bash
set -eu
[[ $GGML_HEXAGON_DEVICES == HTP0 && $GGML_HEXAGON_MM_SELECT == 2 &&
   $GGML_HEXAGON_OPLOWER == 0 && $GGML_HEXAGON_GDN_SELECT == 1 &&
   -z ${LLAMA_ARG_HOST:-} && -z ${VK_DRIVER_FILES:-} ]] || exit 80
expect=$(<"$HOME/mode")
case "$expect" in
    absent) echo '  Vulkan0: Adreno';;
    device) [[ "$*" == --list-devices ]]; echo '  HTP0: NPU';;
    die) exit 42;;
    noack) echo 'no compute';;
    local*)
        [[ " $* " == *' --host 127.0.0.1 '* && " $* " == *' --api-key-file '* &&
           " $* " == *' --ctx-checkpoints 4 '* && $TABLET_PREFIX == "${expect:5}" ]] || exit 81;;
    *)
        [[ " $* " == *' -dev HTP0 '* && " $* " == *' -ub 512 '* && " $* " == *' -ngl 99 '* ]] || exit 82
        echo "tablet-htp: $(<"$HOME/variant") batch acknowledged" >&2
        [[ $(<"$HOME/mode") != spill ]] || echo 'ion pool exhausted'
        [[ $(<"$HOME/mode") != pp ]] || echo 'pp1024 tg64'
        ;;
esac
MOCK
chmod +x "$tmp/mock/"* "$HOME/bin/llama-cli"
for i in llama-bench llama-server; do ln -s llama-cli "$HOME/bin/$i"; done
cp run.sh "$HOME"
export RAM=5000 BUSY=1 LLAMA_ARG_HOST=0.0.0.0 VK_DRIVER_FILES=ignore
check() {
    local rc=0
    echo "$1" >"$HOME/mode"
    bash "$HOME/run.sh" "$2" >"$tmp/log" 2>&1 || rc=$?
    if [[ $rc != "$3" ]]; then
        cat "$tmp/log"
        echo "$1/$2 expected $3 got $rc"; exit 1
    fi
}
for mode in fastrpc queue; do
    echo "$mode" >"$HOME/variant"
    check absent probe 7
    check device probe 0
    check die canary 42
    check noack canary 8
    check spill canary 9
    check success canary 0
    check success sample 0
    check success bench 10
    check pp bench 0
    BUSY=0 check success canary 3
    RAM=1000 check success canary 5
    check local0 serve 0
    check local1 prefix 0
    [[ $(stat -c %a "$HOME/.local/state/hex-v79/local.key") == 600 ]]
    MODEL="$HOME/absent" check success bench 4
    echo "14 mock cases passed for $mode"
done
