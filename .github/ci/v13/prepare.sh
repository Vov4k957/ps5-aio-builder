#!/usr/bin/env bash
set -euo pipefail
ci=$(cd "$(dirname "$0")" && pwd)
llama="$PWD/third_party/llama.cpp"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
ui="$PWD/third_party/ps5-homebrew-ui"
git -C "$ui" apply --check "$ci/ui.patch"
git -C "$ui" apply "$ci/ui.patch"
git apply --check "$ci/app.patch"
git apply "$ci/app.patch"
grep -Fq 'kPages = 2;' ps5/app/dashboard.hpp
grep -Fq 'kSettingsPage = 1;' ps5/app/dashboard.hpp
grep -Fq '{ "Home", "Settings" }' ps5/app/dashboard.cpp
grep -Fq 'case kHomePage: draw_home(scene)' ps5/app/dashboard.cpp
grep -Fq 'draw_settings(scene)' ps5/app/dashboard.cpp
grep -Fq 'push(live_.gen_history, live_.gen_tps)' ps5/app/stats.cpp
! grep -Eq 'push\(live_\.(temp|power|cpu|gpu)_history' ps5/app/stats.cpp || exit 1
cp "$ci/0114-v13.patch" patches/
scripts/apply-patches.sh "$llama" "$PWD"/patches/*.patch "$PWD"/patches/fleet/*.patch
