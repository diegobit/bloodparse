#!/usr/bin/env bash
# Installs the pinned Blood compiler, the checksum-verified PDFium build LiteParse uses, Tesseract and resvg.
set -euo pipefail
cd "$(dirname "$0")/.."
BLOOD=0.0.25
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p vendor
if [ "$(blood --version 2>/dev/null | awk '{print $2}')" != "$BLOOD" ]; then
  # Through git, not raw.githubusercontent.com, which Claude's cloud sessions may block.
  if [ ! -d vendor/blood-installer ]; then
    git clone -q --depth 1 --filter=blob:none --sparse --branch "v$BLOOD" https://github.com/anomalyco/blood vendor/blood-installer
    git -C vendor/blood-installer sparse-checkout set tools/install
  fi
  sh vendor/blood-installer/tools/install/install.sh --version "$BLOOD"
fi
case "$(uname -sm)" in
  "Linux x86_64") a=pdfium-linux-x64; sum=710f32f225a40161fe08d0abadb900661a85a7995ce618d7e56825ec6521df75; lib=libpdfium.so ;;
  "Darwin arm64") a=pdfium-mac-arm64; sum=aa30b19e440283100ca716ed3f9cd920a2069e52de0dfbcfc614ab3f21df6ff8; lib=libpdfium.dylib ;;
  *) echo "unsupported platform: $(uname -sm)" >&2; exit 1 ;;
esac
if [ ! -f "vendor/lib/$lib" ]; then
  curl -fsSL --retry 5 "https://github.com/run-llama/pdfium-binaries/releases/download/chromium%2F8193/$a.tgz" -o vendor/pdfium.tgz
  if command -v sha256sum >/dev/null; then got=$(sha256sum vendor/pdfium.tgz); else got=$(shasum -a 256 vendor/pdfium.tgz); fi
  [ "${got%% *}" = "$sum" ] || { echo "PDFium checksum mismatch" >&2; exit 1; }
  tar -xzf vendor/pdfium.tgz -C vendor
fi
scripts/build_tesseract.sh # takes a few minutes the first time
scripts/build_resvg.sh
# For the tests and scripts/compare_tesseract.py. bp itself downloads what it needs; see README.md.
eng=vendor/tessdata/eng.traineddata
if [ ! -f "$eng" ]; then
  mkdir -p vendor/tessdata
  curl -fsSL --retry 5 https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/eng.traineddata -o "$eng.part"
  if command -v sha256sum >/dev/null; then got=$(sha256sum "$eng.part"); else got=$(shasum -a 256 "$eng.part"); fi
  [ "${got%% *}" = 8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba ] || { echo "eng.traineddata checksum mismatch" >&2; exit 1; }
  mv "$eng.part" "$eng"
fi
blood pkg fetch # the packages in package.lock
echo 'Ready. Add Blood to your PATH: export PATH="$HOME/.blood/bin:$PATH"'
