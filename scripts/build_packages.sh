#!/usr/bin/env bash
# Builds the Python wheel and the Node package into packages/dist, around ./bp as it is now: run `blood build -o ./bp` first.
# Linux on x86-64 only. Publishes nothing. With "engine" it stops after putting the program into both packages, which is
# enough to run their tests from the source tree.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -sm)" = "Linux x86_64" ] || { echo "the packages are only built on Linux x86-64" >&2; exit 1; }
[ -x bp ] || { echo "there is no ./bp: run blood build -o ./bp" >&2; exit 1; }
tools=vendor/.packaging # with a dot: Blood refuses the links of a venv elsewhere
if [ "$(cat $tools/done 2>/dev/null)" != 1 ]; then
  rm -rf $tools
  python3 -m venv $tools
  $tools/bin/pip install -q --disable-pip-version-check patchelf==0.19.3.0 build==1.6.1 hatchling==1.33.0 pytest==9.2.0 mypy==2.5.0
  echo 1 >$tools/done
fi

# the program, the library it loads from its own folder, and the licenses of what is in them
blood="$HOME/.blood/toolchains/v0.0.25"
for package in packages/python/bloodparse packages/node; do
  engine=$package/engine
  rm -rf "$engine"
  mkdir -p "$engine/licenses/pdfium"
  cp bp "$engine/bloodparse"
  $tools/bin/patchelf --set-rpath '$ORIGIN' "$engine/bloodparse"
  cp vendor/lib/libpdfium.so "$engine/"
  cp vendor/LICENSE "$engine/licenses/pdfium/LICENSE"
  cp vendor/licenses/* "$engine/licenses/pdfium/"
  cp packages/licenses/* "$engine/licenses/"
  cp vendor/resvg/licenses.txt "$engine/licenses/resvg.txt"
  cp LICENSE "$engine/licenses/tesseract.txt" # Apache-2.0, like bloodparse
  cp "$blood/LICENSE" "$engine/licenses/blood.txt"
  cp "$blood/THIRD-PARTY-NOTICES.md" "$blood/UNICODE-LICENSE.txt" "$engine/licenses/"
done
cp LICENSE NOTICE packages/python/
cp LICENSE NOTICE packages/node/
[ "${1:-}" = engine ] && exit 0

rm -rf packages/dist
mkdir -p packages/dist
$tools/bin/python -m build --wheel --no-isolation --outdir packages/dist packages/python >/dev/null
(
  cd packages/node
  npm ci --no-audit --no-fund --silent
  npm run --silent build
  npm pack --silent --pack-destination ../dist >/dev/null
)
ls -l packages/dist
