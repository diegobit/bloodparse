#!/usr/bin/env bash
# Installs the wheel and the Node packages of scripts/build_packages.sh in a new folder each, and runs their tests there.
# Unpacks the archive too.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
wheel=$(echo packages/dist/*.whl)
archive=$(echo packages/dist/*.tar.gz)
program=$(echo packages/dist/bloodparse-*-*-*.tgz) # its name ends with the version, after a system
tarball=packages/dist/bloodparse-${program##*-}
[ -f "$wheel" ] && [ -f "$archive" ] && [ -f "$program" ] && [ -f "$tarball" ] || { echo "run scripts/build_packages.sh first" >&2; exit 1; }
new=$(mktemp -d)
trap 'rm -rf "$new"' EXIT
unset LD_LIBRARY_PATH DYLD_LIBRARY_PATH # the program must find PDFium by itself

test_python() {
  python3 -m venv "$new/python"
  "$new/python/bin/pip" install -q --disable-pip-version-check "$wheel" pytest==9.2.0 mypy==2.5.0
  own_library "$(echo "$new"/python/lib/python*/site-packages/bloodparse/engine)"
  same_version "$new/python/bin/bloodparse" "$wheel"
  (cd "$new" && python/bin/pytest -q -p no:cacheprovider "$root/packages/python/tests")
  (cd packages/python && "$new/python/bin/mypy" --cache-dir "$new/mypy")
}

test_node() {
  mkdir "$new/node"
  echo '{"private": true}' >"$new/node/package.json"
  npm install --prefix "$new/node" --offline --no-audit --no-fund --silent "$root/$tarball" "$root/$program"
  own_library "$(echo "$new"/node/node_modules/@bloodparse/*/engine)"
  same_version "$new/node/node_modules/.bin/bloodparse" "$tarball"
  cp -r packages/node/tests "$new/node/tests"
  ln -s "$root/packages/node/node_modules/@types" "$new/node/node_modules/@types"
  (
    cd "$new/node"
    BLOODPARSE_FIXTURES=$root/fixtures node --test --test-reporter=dot tests/*.test.mjs
    "$root/packages/node/node_modules/.bin/tsc" --noEmit --strict --module nodenext --target es2022 --types node tests/types/*
  )
}

test_archive() {
  mkdir "$new/archive" "$new/links"
  tar -xzf "$archive" -C "$new/archive"
  own_library "$new/archive/bloodparse"
  # as scripts/install.sh and Homebrew set it up
  ln -s "$new/archive/bloodparse/bloodparse" "$new/links/bloodparse"
  same_version "$new/links/bloodparse" "$tarball"
  "$new/links/bloodparse" parse --no-ocr --quiet fixtures/pdf/sample.pdf >/dev/null
}

# whether the program in folder $1 loads the PDFium beside it
own_library() {
  local folder loaded pdf
  pdf=$root/fixtures/pdf/$(ls "$root/fixtures/pdf" | grep -m 1 'pdf$') # it is loaded once it reads a PDF
  if [ "$(uname -s)" = Darwin ]; then
    folder=$(cd "$1" && pwd -P)
    loaded=$(DYLD_PRINT_LIBRARIES=1 "$1/bloodparse" parse --no-ocr --pdf-reader pdfium "$pdf" 2>&1 >/dev/null)
    [[ $loaded == *"$folder/libpdfium.dylib"* ]]
  else
    loaded=$(LD_DEBUG=files "$1/bloodparse" parse --no-ocr --pdf-reader pdfium "$pdf" 2>&1 >/dev/null)
    [[ $loaded == *"calling init: $1/libpdfium.so"* ]]
  fi || { echo "$1: loads another PDFium" >&2; return 1; }
}

# whether the command $1 has the version in the name of the file $2
same_version() {
  local version
  version=$("$1" --version)
  version=${version##* }
  case "$2" in *-"$version"[-.]*) ;; *) echo "$2: its program says it is $version" >&2; return 1 ;; esac
}

test_python >"$new/python.log" 2>&1 & python=$!
test_node >"$new/node.log" 2>&1 & node=$!
bad=0
test_archive || bad=1
wait $python || bad=1
wait $node || bad=1
cat "$new/python.log" "$new/node.log"
exit $bad
