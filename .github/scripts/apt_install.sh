#!/usr/bin/env bash
# apt でパッケージを入れる。まれに配布元の応答が止まって何十分も固まるので、時間を区切ってやり直す
# 使い方: bash .github/scripts/apt_install.sh ffmpeg fonts-noto-cjk
set -u
O="-o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::Retries=3"
for i in 1 2 3 4; do
  sudo timeout -k 10 100 apt-get $O update -qq || true
  if sudo timeout -k 10 300 apt-get $O install -y --no-install-recommends "$@"; then exit 0; fi
  echo "インストールをやり直します（$i 回目）"
  sudo dpkg --configure -a || true
  sleep 5
done
echo "::error::インストールできない: $*"
exit 1
