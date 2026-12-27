#!/bin/sh
# テスト用ランナー sbrun を作る (SameBoy 1.0.2 のソースを .cache/ に取得)
set -e
cd "$(dirname "$0")"; D="$PWD"; S="$D/.cache/SameBoy-1.0.2"
[ -d "$S" ] || { mkdir -p .cache; curl -sfL https://github.com/LIJI32/SameBoy/archive/refs/tags/v1.0.2.tar.gz | tar xz -C .cache; }
cd "$S"; clang -O2 -w -std=gnu11 -DGB_INTERNAL -DGB_VERSION='"1.0.2"' -DGB_COPYRIGHT_YEAR='"2025"' -D_GNU_SOURCE -ICore "$D/sbrun.c" Core/*.c -o "$D/sbrun" -lm
