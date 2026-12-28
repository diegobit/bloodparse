#!/usr/bin/env bash
# Runs a command that finds none of the fonts of macOS: scripts/without_mac_fonts.sh python3 scripts/compare.py
#
# For text whose font isn't in the PDF, PDFium takes a font of the system, and its measures end up in the output. The
# outputs in fixtures are LiteParse's on Linux without such fonts, where PDFium uses those it has itself, as it does here.
# LiteParse and bp still give the same as each other with the fonts of a Mac, but not what is saved.
set -euo pipefail
[ "$(uname -s)" = Darwin ] || exec "$@"
# ps has rights of its own, with which nothing may start in a sandbox
exec sandbox-exec -D "HOME=$HOME" -p '
(version 1)
(allow default)
(allow process-exec (with no-sandbox) (literal "/bin/ps"))
(deny file-read*
  (subpath "/System/Library/Fonts") (subpath "/Library/Fonts") (subpath "/System/Library/AssetsV2")
  (subpath (string-append (param "HOME") "/Library/Fonts")))
' "$@"
