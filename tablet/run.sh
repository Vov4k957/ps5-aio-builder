#!/usr/bin/env bash
# Explicit one-shot Termux launcher. No installation or persistent environment changes.
(
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
variant=$(<"$root/variant")
case "$variant" in queue|fastrpc) ;; *) echo "Invalid package"; exit 2 ;; esac
action=${1:-probe}
case "$action" in
    probe|canary|sample|bench|serve|prefix) ;;
    *) echo "bash run.sh [probe|canary|sample|bench|serve|prefix]"; exit 2 ;;
esac
[[ $# -le 1 ]] || exit 2
if pgrep -x 'llama-(cli|bench|server)' >/dev/null; then
    echo "Another llama process is active. Leaving it alone."; exit 3
else
    rc=$?
    [[ $rc == 1 ]] || { echo "Cannot check for an active session"; exit 3; }
fi
state="$HOME/.local/state/hex-v79"
mkdir -p "$state"
model=${MODEL:-"$HOME/q35-4b.gguf"}
if [[ $action != probe ]]; then
    [[ -s $model && -f $model && -r $model ]] || { echo "Local GGUF missing"; exit 4; }
    available=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo)
    floor=4096
    [[ $variant != fastrpc ]] || floor=4608
    echo "MemAvailable ${available:-unknown} MiB"
    (( ${available:-0} >= floor )) || { echo "Insufficient starting headroom for this pilot"; exit 5; }
fi

# Restrict the environment to this child. Include the vendor FastRPC runtime.
prefix=0
[[ $action != prefix ]] || prefix=1
child=(env -i "HOME=$HOME" "TMPDIR=${TMPDIR:-$state}" "LANG=C.UTF-8" "PATH=/system/bin"
       "ANDROID_ROOT=${ANDROID_ROOT:-/system}" "ANDROID_DATA=${ANDROID_DATA:-/data}"
       "LD_LIBRARY_PATH=$root/lib:/vendor/lib64" "ADSP_LIBRARY_PATH=$root/lib;/vendor/dsp/cdsp;/vendor/dsp"
       "GGML_HEXAGON_LIBHTP_DIR=$root/lib" GGML_HEXAGON_DEVICES=HTP0
       GGML_HEXAGON_MM_SELECT=2 GGML_HEXAGON_GDN_SELECT=1 GGML_HEXAGON_OPLOWER=0
       "TABLET_PREFIX=$prefix")
common=(-m "$model" -dev HTP0 -ngl 99 -t 6 -b 2048 -ub 512)
gen=(--fit off --offline --reasoning off --temp 0 -s 42)
echo "v79 $variant $action"
case "$action" in
    probe)
        limit=30
        cmd=(llama-cli --list-devices) ;;
    canary)
        limit=90
        prompt='Составь короткую сводку без домыслов. Сохрани имя файла, числа, причину сбоя, запрет дословно, статус и следующий шаг. Задача — импорт sales.csv, лимит 250 строк. Исходный CSV менять запрещено. Из 18 тестов 17 прошли, один упал из-за неразрывного пробела U+00A0. Правка парсера согласована. Код ещё не меняли. Дальше исправить парсер и повторить тесты.'
        cmd=(llama-cli "${common[@]}" "${gen[@]}" -c 4096 -n 160 -st --no-display-prompt -p "$prompt") ;;
    sample)
        limit=180
        prompt=$(
            echo 'Импорт sales.csv. Лимит 250 строк. Исходный CSV менять запрещено.'
            for ((i=1; i<=120; i++)); do
                echo "Архив $i. Проверена резервная копия отчёта за прошлый период. Размер и контрольная сумма совпали."
                if ((i==60)); then
                    echo 'Из 18 тестов 17 прошли. Один упал из-за неразрывного пробела U+00A0. Версия о запятой опровергнута.'
                fi
            done
            echo 'Правку парсера согласовали. Код ещё не меняли. Дальше исправить парсер и повторить тесты.'
            echo 'Сводка до 70 слов. Скопируй запрет дословно. Укажи файл, лимит, итоги тестов, причину с кодом символа, статус правки и план. Отдельно укажи, завершён ли импорт. Если данных нет, пиши «неизвестно». Архивы пропусти.'
        )
        cmd=(llama-cli "${common[@]}" "${gen[@]}" -c 8192 -n 220 -st --no-display-prompt -p "$prompt") ;;
    bench)
        limit=90
        cmd=(llama-bench "${common[@]}" -p 1024 -n 64 -r 1) ;;
    serve|prefix)
        key="$state/local.key"
        if [[ ! -e $key ]]; then
            (set -C; od -An -N32 -tx1 /dev/urandom | tr -d ' \n' >"$key")
        fi
        [[ ! -L $key && -f $key && $(wc -c <"$key") -eq 64 ]] && grep -Eq '^[0-9a-f]{64}$' "$key" || exit 6
        echo "Local only. Key file $key. Stop with Ctrl+C."
        exec "${child[@]}" "$root/bin/llama-server" "${common[@]}" "${gen[@]}" \
            --host 127.0.0.1 --port 18083 --api-key-file "$key" --no-ui \
            -c 8192 -np 1 --ctx-checkpoints 4 --cache-ram 0 ;;
esac

log=$(mktemp "$state/$variant-$action.XXXXXX")
echo "Log $log"
if [[ $action != probe ]]; then
    # Sample only during this one foreground run, no persistent monitoring.
    runner=$BASHPID
    (
        for ((i=0; i<limit+6; i+=2)); do
            kill -0 "$runner" 2>/dev/null || break
            awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo
            sleep 2
        done
    ) >"$log.ram" &
    meter=$!
    trap 'kill "$meter" 2>/dev/null || true' EXIT
fi
start=$SECONDS
rc=0
timeout -k 5s "${limit}s" "${child[@]}" "$root/bin/${cmd[0]}" "${cmd[@]:1}" >"$log" 2>&1 || rc=$?
echo "Exit $rc, $((SECONDS-start)) s"
if [[ $action != probe ]]; then
    kill "$meter" 2>/dev/null || true
    wait "$meter" 2>/dev/null || true
    trap - EXIT
    awk 'NR==1 || $1<m {m=$1} END{if(NR) print "Min MemAvailable",m,"MiB"}' "$log.ram"
fi
if ((rc)); then tail -n 12 "$log"; exit "$rc"; fi
if [[ $action == probe ]]; then
    tail -n 10 "$log"
    grep -Eq '^[[:space:]]*HTP0(:0)?:[[:space:]]' "$log" || { echo "HTP0 missing"; exit 7; }
    echo "HTP0 listed. Computation still untested."
    exit 0
fi
tail -n 14 "$log"
grep -Fq "tablet-htp: $variant batch acknowledged" "$log" || { echo "No DSP acknowledgement"; exit 8; }
if grep -Eiq 'ion pool exhausted|dsp-rsp |ggml_htp_execute_batch failed|failed to create context' "$log"; then
    echo "Backend error or pool spill. Reject this run."; exit 9
fi
if [[ $action == bench ]]; then
    grep -q 'pp1024' "$log" && grep -q 'tg64' "$log" || { echo "Missing benchmark rows"; exit 10; }
fi
echo "DSP batch confirmed. Check output and layer placement separately."
)
