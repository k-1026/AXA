#!/bin/zsh
# HTML → PNG (2배 해상도). 저장소 루트에서: zsh 발표/시각자료/_src/render.sh
# 한글 경로 문제를 피하려고 영문 임시 폴더에 복사해서 찍고 다시 옮김
set -e
SRC="${0:A:h}"; OUT="${SRC:h}"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
TMP=$(mktemp -d /tmp/axa-vis.XXXX)
while IFS=$'\t' read -r name w h; do
  cp "$OUT/$name.html" "$TMP/v.html"
  perl -e 'alarm 40; exec @ARGV' "$CHROME" --headless=new --user-data-dir="$TMP/profile" --no-first-run --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
    --window-size="$w,$h" --virtual-time-budget=4000 --screenshot="$TMP/v.png" "file://$TMP/v.html" >/dev/null 2>&1 || true
  [ -f "$TMP/v.png" ] || { echo "FAIL $name"; continue; }
  mv "$TMP/v.png" "$OUT/$name.png"
  echo "ok $name"
done < "$SRC/manifest.tsv"
rm -rf "$TMP"
