#!/usr/bin/env bash
# Builds the Python wheel and the Node package into packages/dist, around ./bp as it is now: run
# scripts/build_release.sh first, or `blood build -o ./bp` to try something out.
# For the system it runs on: Linux on x86-64 or macOS on Apple Silicon. Publishes nothing. With "engine" it stops after
# putting the program into both packages, which is enough to run their tests from the source tree.
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -sm)" in
  "Linux x86_64") pdfium=libpdfium.so; patchelf=patchelf==0.19.3.0 ;;
  "Darwin arm64") pdfium=libpdfium.dylib; patchelf= ;;
  *) echo "the packages are only built on Linux x86-64 and macOS arm64" >&2; exit 1 ;;
esac
[ -x bp ] || { echo "there is no ./bp: run scripts/build_release.sh" >&2; exit 1; }
tools=vendor/.packaging # with a dot: Blood refuses the links of a venv elsewhere
if [ "$(cat $tools/done 2>/dev/null)" != 1 ]; then
  rm -rf $tools
  python3 -m venv $tools
  $tools/bin/pip install -q --disable-pip-version-check $patchelf build==1.6.1 hatchling==1.33.0 pytest==9.2.0 mypy==2.5.0
  echo 1 >$tools/done
fi

# the program, the library it loads from its own folder, and the licenses of what is in them
blood="${BLOOD_HOME:-$HOME/.blood}/toolchains/v0.0.26"
for package in packages/python/bloodparse packages/node; do
  engine=$package/engine
  rm -rf "$engine"
  mkdir -p "$engine/licenses/pdfium"
  cp bp "$engine/bloodparse"
  cp "vendor/lib/$pdfium" "$engine/"
  if [ -n "$patchelf" ]; then
    $tools/bin/patchelf --set-rpath '$ORIGIN' "$engine/bloodparse"
  else
    built_with=$(otool -L "$engine/bloodparse" | awk -v name="$pdfium" 'NR > 1 && index($0, name) { sub(/^[ \t]+/, ""); sub(/ \(compatibility.*/, ""); print }')
    if [ -n "$built_with" ]; then # without vendor/start
      # it says nothing when there is no such path to change, so look at both sides of it
      install_name_tool -change "$built_with" "@loader_path/$pdfium" "$engine/bloodparse"
      [ "$(otool -L "$engine/bloodparse" | grep -F "$pdfium" | sed 's/ (compatibility.*//' | tr -d '\t')" = "@loader_path/$pdfium" ] ||
        { echo "$engine/bloodparse would load PDFium from elsewhere" >&2; exit 1; }
    else
      # it looks beside itself first, and then where it was built, which is taken out (start_mac/late_library.c)
      python3 - "$engine/bloodparse" <<'PYTHON'
import re, sys
program = open(sys.argv[1], "rb").read()
mark = rb"(bloodparse looks for PDFium in:)(/[^\0]*/libpdfium\.dylib)\0"
program, count = re.subn(mark, lambda m: m[1] + bytes(len(m[2]) + 1), program)
if count != 1:
    sys.exit(f"{sys.argv[1]} says {count} times where PDFium is, not once")
with open(sys.argv[1], "r+b") as file:
    file.write(program)
PYTHON
    fi
    install_name_tool -id "@loader_path/$pdfium" "$engine/$pdfium"
    codesign --force --sign - "$engine/$pdfium" "$engine/bloodparse" # only so that they start: signed by nobody
  fi
  cp vendor/LICENSE "$engine/licenses/pdfium/LICENSE"
  cp vendor/licenses/* "$engine/licenses/pdfium/"
  cp packages/licenses/leptonica.txt "$engine/licenses/"
  # a Mac has a C++ library of its own, which the program loads
  [ "$(uname -s)" = Darwin ] || cp packages/licenses/gcc-runtime.txt "$engine/licenses/"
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
  # package.json says Linux on x86-64, so npm has to be told that this is fine too
  if [ "$(uname -s)" = Darwin ]; then npm ci --force --no-audit --no-fund --silent; else npm ci --no-audit --no-fund --silent; fi
  npm run --silent build
  if [ "$(uname -s)" = Darwin ]; then
    # pack a copy that says macOS
    copy=$(mktemp -d)
    trap 'rm -rf "$copy"' EXIT
    cp -R bin dist engine README.md LICENSE NOTICE package.json "$copy/"
    (cd "$copy" && npm pkg set 'os[0]=darwin' 'cpu[0]=arm64' && npm pkg delete libc)
    npm pack --silent --pack-destination ../dist "$copy" >/dev/null
  else
    npm pack --silent --pack-destination ../dist >/dev/null
  fi
)
ls -l packages/dist
