#!/usr/bin/env bash
set -euo pipefail
export PATH="$PWD/.build/preprint/.TinyTeX/bin/x86_64-linux:$PATH"
export SOURCE_DATE_EPOCH=1798156800 FORCE_SOURCE_DATE=1 TZ=UTC
out="$PWD/.build/distance/tex"
mkdir -p "$out"
for pass in 1 2; do
    pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -output-directory="$out" paper/distance.tex > "$out/build.log" || { tail -30 "$out/build.log"; exit 1; }
done
if grep -E 'Overfull|Underfull|Missing character|Warning:' "$out/build.log" | grep -v 'epstopdf Warning: Shell escape'; then exit 1; fi
pdffonts "$out/distance.pdf" | awk 'NR>2 && ($0 ~ /Type 3/ || $0 !~ /yes +[a-z]+ +[a-z]+ +[0-9]+ +[0-9]+ *$/) {exit 1}'
cp "$out/distance.pdf" paper/distance.pdf
sha256sum paper/distance.pdf
