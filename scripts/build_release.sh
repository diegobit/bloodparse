#!/usr/bin/env bash
# Builds ./bp to give to others, before scripts/build_packages.sh puts it into the packages: slower to build than with
# `blood build -o ./bp`, and faster to run. Same output. Usage: build_release.sh [OUT], where OUT is ./bp if left out.
set -euo pipefail
out=${1:-./bp}
case $# in 0) ;; *) case $out in /*) ;; *) out=$PWD/$out ;; esac ;; esac
cd "$(dirname "$0")/.."
flags=()
# not tried on a Mac, which gets the everyday build
if [ "$(uname -s)" = Linux ]; then
  # LLVM optimizes across the parts of the program, which takes LLVM's own linker
  if command -v ld.lld >/dev/null; then
    flags=(--lto thin)
  else
    echo "ld.lld is missing (Ubuntu: apt-get install lld), so this builds without link-time optimization: ./bp will be slower" >&2
  fi
fi
blood build "${flags[@]+"${flags[@]}"}" -o "$out"
