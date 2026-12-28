#!/usr/bin/env bash
# Tests bloodparse as a Blood package: builds packages/blood/sample outside this repository, against this checkout as Git
# would give it to someone else, with uncommitted changes, and runs it. Needs vendor, from scripts/setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/repo"
git ls-files -z --cached --others --exclude-standard | while IFS= read -r -d '' f; do [ -e "$f" ] && printf '%s\0' "$f"; done |
  tar --null -T - -cf - | tar -xf - -C "$work/repo"
version=$(sed -n 's/^    version: "\(.*\)"$/\1/p' package.blood)
grep -q "^priv const VERSION: str = \"$version\"$" program/commands.blood || { echo "the program has another version than $version" >&2; exit 1; }
scripts/setup.sh --libraries "$work/libraries"
python3 scripts/make_table_model.py "$work" plain
cd "$work/repo"
git init -q
git add -A
git -c user.name=test -c user.email=test@example.invalid -c commit.gpgsign=false commit -qm test
git tag "v$version"
cp -r packages/blood/sample "$work/sample"
cd "$work/sample"
grep -q "tag: \"v$version\"" package.blood || { echo "the sample asks for another version than $version" >&2; exit 1; }
sed -i.old "s|https://github.com/doug-andrade/bloodparse.git|file://$work/repo|" package.blood
rm package.blood.old
export LIBRARY_PATH="$work/libraries" LD_LIBRARY_PATH="$work/libraries"
export DOCUMENTS="$root/fixtures" TABLE_MODEL="$work/plain.bin" TESSDATA_PREFIX="$root/vendor/tessdata"
blood pkg lock
blood check
blood test
blood build -o sample
./sample "$DOCUMENTS/pdf/sample.pdf" | grep "Sample PDF"
./sample "$DOCUMENTS/pdf/receipt_scan.pdf" | grep "T-Shirt XL" # a scan, read with Tesseract
echo "ok: the sample project builds and runs"
