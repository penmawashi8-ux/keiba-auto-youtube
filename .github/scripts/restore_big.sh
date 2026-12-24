#!/usr/bin/env bash
# research-output の sim/<名前> を <出力先> に書き出す。分けて保存された大きい動画（.part00…）はつなぐ。無ければ何も作らない
# 使い方: restore_big.sh 名前 出力先   （事前に git fetch origin research-output で FETCH_HEAD を作っておく）
set -eo pipefail
parts=$(git ls-tree --name-only FETCH_HEAD sim/ | grep -F "sim/$1.part" | sort || true)
rm -f "$2"
if [ -n "$parts" ]; then
  for p in $parts; do git show "FETCH_HEAD:$p" >> "$2"; done
elif git cat-file -e "FETCH_HEAD:sim/$1" 2>/dev/null; then
  git show "FETCH_HEAD:sim/$1" > "$2"
fi
exit 0
