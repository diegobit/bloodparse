#!/usr/bin/env bash
# Builds resvg, which draws SVG files, into vendor/resvg: the version LiteParse uses, as a static library with its C
# interface and one function more. Needs Git and Rust; bp itself needs neither.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD/vendor/resvg"
work="$PWD/vendor/resvg-build"
# a change to these scripts calls for another build
key=$(cat scripts/build_resvg.sh scripts/resvg_licenses.py | cksum)
[ "$(cat "$root/done" 2>/dev/null)" = "$key" ] && exit 0
command -v cargo >/dev/null || { echo "Rust is needed to build resvg: https://rustup.rs" >&2; exit 1; }
rm -rf "$root" "$work"
mkdir -p "$root/lib"
git -c advice.detachedHead=false clone -q --depth 1 --branch v0.50.0 https://github.com/linebender/resvg "$work"
[ "$(git -C "$work" rev-parse HEAD)" = 5bdbae64eefadc4bf0caa56dcf91702037929086 ] || { echo "resvg v0.50.0 is not the commit it was" >&2; exit 1; }
# Cargo.lock has a checksum for every crate. LiteParse has newer versions of these two, and the older roxmltree lets a
# file whose elements go too deep end the program.
newer() {
    grep -A3 "^name = \"$1\"" "$work/Cargo.lock" | grep -q "$3" || { echo "$1 $2 is not in resvg's Cargo.lock" >&2; exit 1; }
    sed -i.old "/^name = \"$1\"/,/^checksum/{s/$2/$4/;s/$3/$5/;};s/\"$1 $2\"/\"$1 $4\"/" "$work/Cargo.lock"
}
newer base64 0.23.0 b25655df2c3cdd83c5e5b293b88acd880332b2ddadd7c30ac43144fdc0033da9 \
    0.23.1 ac07cdecf99051d9a5238b80f35af32cdeba5b336e55d957b318b50137e18da5
newer roxmltree 0.21.1 f1964b10c76125c36f8afe190065a4bf9a87bf324842c05701330bba9f1cacbb \
    0.21.2 9da7f59328b09405b181fee1018925fad50f157afb43c0c0f5c522c256dd5907
# The C interface has no way to keep an SVG file from showing pictures out of other files.
cat >>"$work/crates/c-api/lib.rs" <<'RUST'

/// Added by bloodparse: pictures named by a path are left out. Those inside the SVG file stay.
#[unsafe(no_mangle)]
pub extern "C" fn bloodparse_block_linked_files(opt: *mut resvg_options) {
    cast_opt(opt).image_href_resolver.resolve_string = Box::new(|_, _| None);
}
RUST
# or the program would name the folders of whoever builds it, and so their account
between=$'\x1f' # and not a space, which may be in a path
CARGO_ENCODED_RUSTFLAGS="--remap-path-prefix=${CARGO_HOME:-$HOME/.cargo}=cargo$between--remap-path-prefix=$PWD=bloodparse$between--remap-path-prefix=$(rustc --print sysroot)=rust"
export CARGO_ENCODED_RUSTFLAGS
cargo rustc -q --release --locked --manifest-path "$work/crates/c-api/Cargo.toml" --target-dir "$work/out" --crate-type staticlib
cp "$work/out/release/libresvg.a" "$root/lib"
python3 scripts/resvg_licenses.py "$work" >"$root/licenses.txt"
rm -rf "$work"
echo "$key" >"$root/done"
