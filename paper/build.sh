#!/usr/bin/env bash
# Usage: ./build.sh [all|en|zh]
set -euo pipefail
cd -- "$(dirname -- "$0")"
case "${1:-all}" in
  all) targets=(en zh) ;;
  en|zh) targets=("$1") ;;
  *) echo 'Usage: ./build.sh [all|en|zh]' >&2; exit 2 ;;
esac
if (( $# > 1 )); then echo 'Usage: ./build.sh [all|en|zh]' >&2; exit 2; fi
for app in xelatex bibtex; do
  command -v "$app" >/dev/null || { echo "Missing $app. See README.md." >&2; exit 1; }
done
mkdir -p build
for lang in "${targets[@]}"; do
  doc="GingerGrid-$lang"
  run_tex() {
    xelatex -no-shell-escape -file-line-error -interaction=nonstopmode -halt-on-error -output-directory=build "$doc.tex"
  }
  run_tex
  bibtex "build/$doc"
  run_tex
  run_tex
  if grep -Eq 'undefined references|undefined citations|Citation .+ undefined|Missing character:|Overfull .[hv]box' "build/$doc.log"; then
    echo "Unresolved references, missing glyphs, or overflow. Review build/$doc.log" >&2
    exit 1
  fi
  printf 'Built %s\n' "build/$doc.pdf"
done
