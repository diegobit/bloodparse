#!/bin/sh
# Stands in for LibreOffice in compare_office.py: writes down its arguments, then does as $STAND_IN says.
printf '%s\0' "$@" > "$STAND_IN_LOG"
# all that others could see of any run
case "$STAND_IN" in protected*) { printf '%s\n' "$@"; env; } >> "$STAND_IN_LOG.seen" ;; esac
while [ $# -gt 1 ]; do
    case "$1" in
        -env:UserInstallation=file://*) profile=${1#*=file://}; [ -d "${1#*=file://}" ] || { echo "no directory for the profile" >&2; exit 1; } ;;
        --outdir) out=$2 ;;
    esac
    shift
done
# A protected file opens only with a macro that has the password, "open sesame"
case "$STAND_IN $1" in
    # and that opens it only for reading, as LibreOffice leaves a lock beside the file otherwise
    "protected macro:"*|"protected_slow macro:"*)
        macro=$profile/user/basic/Standard/Module1.xba
        grep -q ooSetupInstCompleted "$profile/user/registrymodifications.xcu" && grep -q '"open sesame"' "$macro" && grep -A1 '"ReadOnly"' "$macro" | grep -q True || exit 0
        cp "$STAND_IN_PDF" "$(sed -n 's,.*storeToURL("file://\([^"]*\)".*,\1,p' "$macro")"
        [ "$STAND_IN" = protected ] || STAND_IN=slow ;;
    protected*) exit 0 ;;
esac
case "$STAND_IN" in
    protected) ;;
    fail) echo "half a message"; echo 'Error: "source" file could not be loaded' >&2; exit 81 ;;
    nothing) echo "convert $1" ;;
    broken) echo "no PDF" > "$out/a.pdf" ;;
    renamed) cp "$STAND_IN_PDF" "$out/some_other name_1_.PDF"; echo x > "$out/a.txt" ;;
    slow) sleep 60 & printf '%s\n' "$$ $!" > "$STAND_IN_LOG.pids"; echo x > "$TMPDIR/lu1.tmp"; wait ;;
    quick) printf '%s\n' "$$" > "$STAND_IN_LOG.pids"; sleep 1; cp "$STAND_IN_PDF" "$out/a.pdf" ;;
    *) cp "$STAND_IN_PDF" "$out/a.pdf" ;;
esac
