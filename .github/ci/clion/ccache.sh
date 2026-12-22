#!/bin/sh
# The real driver always owns the exit status. Never retry a compile.
case "$1" in
  */clang|*/clang++|*/clang-[0-9]*|*/clang++-[0-9]*) ;;
  *) exec "$PS5IDE_CCACHE" "$@" ;;
esac
"$PS5IDE_CCACHE" "$@"
rc=$?
if [ "$rc" = 0 ]; then
  case " $* " in
    *" -c "*|*" @"*)
      python3 -ISB "$GITHUB_WORKSPACE/.github/ci/clion/snapshot.py" record "$@" 2>/dev/null ||
        touch "$GITHUB_WORKSPACE/.ps5ide/incomplete" 2>/dev/null || :
      ;;
  esac
fi
exit "$rc"
