#!/usr/bin/env bash
# Downloads the Noto fonts the PDFs need (Latin + Devanagari + Odia + Bengali) into backend/fonts/.
# Run once locally, and as part of the Render build. Fonts are SIL Open Font License.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p fonts
base="https://github.com/notofonts/notofonts.github.io/raw/main/fonts"
for spec in NotoSans:Regular NotoSans:Bold NotoSansDevanagari:Regular NotoSansOriya:Regular NotoSansBengali:Regular; do
  fam="${spec%%:*}"; style="${spec##*:}"
  out="fonts/${fam}-${style}.ttf"
  [ -s "$out" ] && continue
  echo "fetching $out"
  curl -fsSL "$base/$fam/hinted/ttf/${fam}-${style}.ttf" -o "$out"
done
echo "fonts ready in backend/fonts"
