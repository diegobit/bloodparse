#!/usr/bin/env bash
# Installs the files that scripts/collect_release.sh put into the folder RELEASE on clean systems, from the oldest that they
# are for to new ones, without a network, and reads a PDF, a scan with OCR and a Word file with each. Needs Docker, which
# downloads the systems the first time. For Linux on x86-64. Usage: scripts/test_install.sh RELEASE
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f "${1:-}/github/SHA256SUMS" ] || { echo "usage: scripts/test_install.sh RELEASE" >&2; exit 2; }
release=$(cd "$1" && pwd)
logs=$(mktemp -d)
chmod 755 "$logs" # Homebrew runs as another user
trap 'rm -rf "$logs"' EXIT
python3 - "$logs/word.docx" <<'PYTHON'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w") as file:
    file.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>Read without LibreOffice</w:t></w:r></w:p></w:body></w:document>")
    file.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="a"'
        ' Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    file.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/document.xml"'
        ' ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
PYTHON
cat >"$logs/read.sh" <<'SH'
# $@: the command to try
same() { [ "$(sha256sum)" = "$(sha256sum </logs/$1)" ] || { echo "another $1 than here" >&2; return 1; }; }
"$@" --version
"$@" parse /fixtures/pdf/sample.pdf --no-ocr --quiet | same sample
"$@" parse /fixtures/pdf/receipt_scan.pdf --tessdata-path /tessdata --quiet | same scan
"$@" parse /logs/word.docx --format markdown --quiet | same word
SH
LD_LIBRARY_PATH=vendor/lib ./bp parse fixtures/pdf/sample.pdf --no-ocr --quiet >"$logs/sample"
LD_LIBRARY_PATH=vendor/lib ./bp parse fixtures/pdf/receipt_scan.pdf --tessdata-path vendor/tessdata --quiet >"$logs/scan"
LD_LIBRARY_PATH=vendor/lib ./bp parse "$logs/word.docx" --format markdown --quiet >"$logs/word"

archive='tar -xzf /release/github/bloodparse-linux-x64.tar.gz -C /opt; ln -s /opt/bloodparse/bloodparse /usr/bin; read_with bloodparse'
script='export HOME=/tmp/home BLOODPARSE_DOWNLOADS=file:///release/github; sh /release/github/install.sh; read_with /tmp/home/.local/bin/bloodparse
  sh /release/github/install.sh; read_with /tmp/home/.local/bin/bloodparse' # the second time as an update
pip='pip install -q --no-index --root-user-action=ignore /release/pypi/*manylinux*.whl; read_with bloodparse; read_with python -m bloodparse
  python -c "from bloodparse import LiteParse; assert LiteParse(ocr_enabled=False).parse(\"/fixtures/pdf/sample.pdf\").text"'
npm='npm install -g --silent --offline $(ls /release/npm/*.tgz | grep -v darwin); read_with bloodparse
  cd "$(npm root -g)/bloodparse"
  node -e "new (require(\"bloodparse\").LiteParse)({ocrEnabled:false}).parse(\"/fixtures/pdf/sample.pdf\").then(r=>{if(!r.text)process.exit(1)})"'
brew='mkdir -p ~/tap/Formula; sed "s|https://github.com/.*/v[^/]*/|file:///release/github/|" /release/bloodparse.rb >~/tap/Formula/bloodparse.rb
  cd ~/tap; git init -q; git add .; git -c user.name=t -c user.email=t@t commit -qm t; export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_FROM_API=1
  brew tap -q test/tap ~/tap; brew install -q test/tap/bloodparse; read_with bloodparse; brew test test/tap/bloodparse; brew style test/tap/bloodparse'

pids=()
try() { # name, image, commands
  { docker run --rm --network none --entrypoint bash -v "$release:/release:ro" -v "$PWD/fixtures:/fixtures:ro" \
      -v "$PWD/vendor/tessdata:/tessdata:ro" -v "$logs:/logs:ro" "$2" -euo pipefail -c "read_with() { bash -euo pipefail /logs/read.sh \"\$@\"; }
      $3" >"$logs/$1.log" 2>&1 && echo "ok    $1"; } || { echo "WRONG $1"; sed 's/^/      /' "$logs/$1.log" | tail -20; false; } &
  pids+=($!)
}
wait_all() { for pid in "${pids[@]}"; do wait "$pid" || bad=1; done; pids=(); }
bad=0
try "archive, Debian 10" debian:10 "$archive"
try "archive, Ubuntu 20.04" ubuntu:20.04 "$archive"
try "archive, Debian 12" debian:12 "$archive"
try "archive, Ubuntu 22.04" ubuntu:22.04 "$archive"
wait_all
try "script, AlmaLinux 8" almalinux:8 "$script"
try "script, Fedora" fedora:latest "$script"
try "script, Rocky Linux 9" rockylinux:9 "$script"
wait_all
try "pip, Python 3.10 on Debian 11" python:3.10-slim-bullseye "$pip"
try "npm, Node 20 on Debian 11" node:20-bullseye-slim "$npm"
[ -z "$(docker images -q homebrew/brew)" ] || try "Homebrew" homebrew/brew "$brew" # its image is large, so only if it is there
wait_all
exit $bad
