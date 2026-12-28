#!/bin/sh
# Stands in for LibreOffice in compare_office.py: writes down its arguments, then does as $STAND_IN says.
printf '%s\0' "$@" > "$STAND_IN_LOG"
while [ $# -gt 1 ]; do
    case "$1" in
        -env:UserInstallation=file://*) [ -d "${1#*=file://}" ] || { echo "no directory for the profile" >&2; exit 1; } ;;
        --outdir) out=$2 ;;
    esac
    shift
done
case "$STAND_IN" in
    fail) echo "half a message"; echo 'Error: "source" file could not be loaded' >&2; exit 81 ;;
    nothing) echo "convert $1" ;;
    broken) echo "no PDF" > "$out/a.pdf" ;;
    renamed) cp "$STAND_IN_PDF" "$out/some_other name_1_.PDF"; echo x > "$out/a.txt" ;;
    slow) sleep 60 & printf '%s\n' "$$ $!" > "$STAND_IN_LOG.pids"; echo x > "$TMPDIR/lu1.tmp"; wait ;;
    quick) printf '%s\n' "$$" > "$STAND_IN_LOG.pids"; sleep 1; cp "$STAND_IN_PDF" "$out/a.pdf" ;;
    *) cp "$STAND_IN_PDF" "$out/a.pdf" ;;
esac
