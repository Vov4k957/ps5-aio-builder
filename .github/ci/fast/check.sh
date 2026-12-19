#!/usr/bin/env bash
# Exercise error propagation and cache invalidation in a private workspace.
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"

status=0
BUILD_JOBS=2 PS5LM_COLD=false bash -euo pipefail -c '
    source "$1/parallel.sh"
    broken() { (exit 17); touch skipped; }
    sibling() { touch joined; }
    ps5lm_parallel broken sibling
' test-shell "$ci" || status=$?
[[ $status == 17 && -f joined && ! -e skipped ]]

# Verify a header change without relying on its timestamp or size. Each
# invocation must link and run the executable, even with a warm object cache.
mkdir .github
ln -s "$ci/.." .github/ci
export GITHUB_WORKSPACE="$tmp" PS5LM_COLD=false
source "$ci/host-env.sh"
printf '#include "value.h"\nint read_value(){ return VALUE; }\n' > read.cpp
printf '#include <cstdio>\nint read_value(); int main(){ std::printf("%%d",read_value()); }\n' > main.cpp
for n in 1 1 2; do
    printf '#define VALUE %s\n' "$n" > value.h
    touch -d @1000000000 value.h
    c++ -std=c++17 -O1 -Wall -Werror main.cpp read.cpp -o example
    [[ $(./example) == "$n" ]]
    rm example
done

mkdir src
touch src/example.comp
cat > gen <<'GEN'
#!/usr/bin/env bash
set -eu
echo run >> calls
cp src/common.glsl out.cpp
echo 'out.cpp: src/common.glsl' > out.cpp.d
GEN
chmod +x gen
export PS5LM_SHADER_CACHE="$tmp/shaders" PS5LM_SHADER_ABI=test
generate() {
    python3 "$ci/shader.py" ./gen --glslc ./gen --source src/example.comp --target-cpp out.cpp
    cmp src/common.glsl out.cpp
    grep -Fxq 'out.cpp: src/common.glsl' out.cpp.d
}
echo one > src/common.glsl
generate
rm out.cpp out.cpp.d
generate
[[ $(wc -l < calls) == 1 ]]
echo two > src/common.glsl
generate
echo corrupted > shaders/example.comp/depfile
generate
[[ $(wc -l < calls) == 3 ]]
echo 'Parallel failure, header invalidation and shader recovery tests passed'
