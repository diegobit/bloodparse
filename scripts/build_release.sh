#!/usr/bin/env bash
# Builds ./bp to give to others, before scripts/build_packages.sh puts it into the packages: slower to build than with
# `blood build -o ./bp`, and faster to run. Same output. Usage: build_release.sh [OUT], where OUT is ./bp if left out.
set -euo pipefail
out=${1:-./bp}
case $# in 0) ;; *) case $out in /*) ;; *) out=$PWD/$out ;; esac ;; esac
cd "$(dirname "$0")/.."
flags=()
# LLVM optimizes across the parts of the program
if [ "$(uname -s)" = Darwin ]; then
  flags=(--lto full) # with Apple's linker, and a little faster than thin there
elif command -v ld.lld >/dev/null; then
  flags=(--lto thin) # needs LLVM's own linker
  # the functions that most files need side by side: a sooner start, and less memory (order_functions.py)
  # Blood needs Clang 16, and finds a newer one by itself where plain `clang` is older
  version=$(clang -dumpversion 2>/dev/null) || version=0
  [ -n "${BLOOD_CC:-}" ] || [ "${version%%.*}" -lt 16 ] || export BLOOD_CC=$PWD/scripts/function_order/ordered-clang
else
  echo "ld.lld is missing (Ubuntu: apt-get install lld), so this builds without link-time optimization: ./bp will be slower" >&2
fi
blood build "${flags[@]+"${flags[@]}"}" -o "$out"
