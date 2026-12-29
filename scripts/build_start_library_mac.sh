#!/usr/bin/env bash
# Makes vendor/start/lib/libpdfium.a, for macOS. Programs built here are linked with it in place of libpdfium.dylib, which it
# loads when one of its functions is first called (start_mac/late_library.S). PDFium brings some 600 libraries of the system
# with it, and loading them takes about 2 ms, a third of the time that a small Office file takes.
# On Linux, build_start_libraries.sh does this and more.
set -euo pipefail
cd "$(dirname "$0")/.."
pdfium=$PWD/vendor/lib/libpdfium.dylib
key=$(cat scripts/build_start_library_mac.sh scripts/start_mac/* "$pdfium" <(echo "$pdfium") | cksum)
[ "$(cat vendor/start/done 2>/dev/null)" = "$key" ] && exit 0
rm -rf vendor/start
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/made/lib"
cflags="-arch arm64 -mmacosx-version-min=${MACOSX_DEPLOYMENT_TARGET:-15.0}"
cp scripts/start_mac/late_library.S "$work/jumps.S"
nm -gU "$pdfium" | awk '$2 == "T" && $3 ~ /^_(FPDF|FORM_)/ { print "LATER " substr($3, 2) }' >>"$work/jumps.S"
grep -q '^LATER FPDF_InitLibraryWithConfig$' "$work/jumps.S" || { echo "$pdfium has no FPDF_InitLibraryWithConfig" >&2; exit 1; }
cc $cflags -c "$work/jumps.S" -o "$work/jumps.o"
cc $cflags -O2 -Wall -Wextra -Werror "-DPDFIUM=\"$pdfium\"" -c scripts/start_mac/late_library.c -o "$work/find.o"
ar rcs "$work/made/lib/libpdfium.a" "$work/jumps.o" "$work/find.o"
echo "$key" >"$work/made/done"
mv "$work/made" vendor/start
