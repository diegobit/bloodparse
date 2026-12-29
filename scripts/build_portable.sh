#!/usr/bin/env bash
# Builds ./bp on Linux so that it runs on older systems too (glibc 2.28: Debian 10, Ubuntu 20.04, RHEL 8 and later): runs
# scripts/setup.sh and scripts/build_release.sh in a container with an older system. The rest of the packaging then
# happens outside, with scripts/build_packages.sh. Needs Docker. Takes the files that Git knows, as they are now.
# What the container makes stays in vendor/.portable, so that only the first build takes minutes.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -sm)" = "Linux x86_64" ] || { echo "only for Linux on x86-64; elsewhere use scripts/build_release.sh" >&2; exit 1; }
tree=$PWD/vendor/.portable # with a dot, so that Blood doesn't look into it
key=$(cksum <scripts/portable.Dockerfile) # other compilers call for another build of everything
[ "$(cat "$tree/made_with" 2>/dev/null)" = "$key" ] || rm -rf "$tree"
mkdir -p "$tree/home" "$tree/src/vendor"
echo "$key" >"$tree/made_with"
find "$tree/src" -mindepth 1 -maxdepth 1 ! -name vendor -exec rm -rf {} +
git ls-files -z | tar --null -T - --ignore-failed-read -cf - | tar -xf - -C "$tree/src"

# behind a proxy: its address and, if it has one of its own, the file of its certificates in SSL_CERT_FILE
proxy=() certificates=()
[ -z "${HTTPS_PROXY:-}" ] || proxy=(HTTPS_PROXY)
if [ -n "${SSL_CERT_FILE:-}" ]; then
  certificates=(-v "$SSL_CERT_FILE:/certificates.crt:ro")
  for name in SSL_CERT_FILE CURL_CA_BUNDLE GIT_SSL_CAINFO CARGO_HTTP_CAINFO; do certificates+=(-e "$name=/certificates.crt"); done
fi
docker build -q --network host "${proxy[@]/#/--build-arg=}" -t bloodparse-portable - <scripts/portable.Dockerfile >/dev/null
docker run --rm --network host --user "$(id -u):$(id -g)" "${proxy[@]/#/--env=}" "${certificates[@]}" \
  -v "$tree/src:/bloodparse" -v "$tree/home:/home/builder" -e HOME=/home/builder -w /bloodparse bloodparse-portable \
  bash -euc 'scripts/setup.sh; PATH=$HOME/.blood/bin:$PATH scripts/build_release.sh'
cp "$tree/src/bp" bp
newest=$(grep -aoE 'GLIBC_2\.[0-9]+' bp | sort -uV | tail -1)
echo "./bp needs $newest"
[[ "$(readelf -h bp)" == *"DYN (Position-Independent Executable file)"* ]] || { echo "./bp isn't position independent, which makes attacks easier" >&2; exit 1; }
[ "$(printf '%s\n' "$newest" GLIBC_2.28 | sort -V | tail -1)" = GLIBC_2.28 ] || { echo "that is too new" >&2; exit 1; }
