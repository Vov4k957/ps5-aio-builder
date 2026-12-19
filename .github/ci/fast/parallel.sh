# Each argument names a separate check function. Run bounded waves in child
# shells with errexit enabled, and always join all children before returning.
ps5lm_parallel() {
    local width=${BUILD_JOBS:-4} job pid rc=0
    local -a children=()
    [[ $width =~ ^[1-9][0-9]*$ ]] || return 2
    if ((width > 3)); then width=3; fi
    if [[ ${PS5LM_COLD:-false} == true ]]; then width=1; fi
    while (($#)); do
        children=()
        while (($# && ${#children[@]} < width)); do
            job=$1
            shift
            (set -euo pipefail; "$job") &
            children+=("$!")
        done
        for pid in "${children[@]}"; do
            wait "$pid" || rc=$?
        done
        if ((rc)); then return "$rc"; fi
    done
}
