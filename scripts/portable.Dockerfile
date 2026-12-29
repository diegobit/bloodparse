# The system that scripts/build_portable.sh builds in: old enough (glibc 2.28, of 2018) for what is built there to run on
# most Linux systems in use, with the compilers that give the same speed and safety as a build on Ubuntu 24.04.
FROM quay.io/pypa/manylinux_2_28_x86_64@sha256:277f0f39fe27975b3e40beaab66f459089f574bd0429b84baa319052a9fada8a
# one server for all, as some of the mirrors it would pick refuse proxies
RUN sed -i 's/^mirrorlist=/#mirrorlist=/; s/^# *baseurl=/baseurl=/' /etc/yum.repos.d/almalinux*.repo \
  && http_proxy=${http_proxy:-$HTTPS_PROXY} https_proxy=$HTTPS_PROXY dnf -q install -y cargo ncurses-compat-libs xz \
  && dnf clean all
# Clang makes the machine code of what is written in Blood. AlmaLinux has version 22, with which long PDFs took 10 to 20% longer.
ADD --checksum=sha256:54ec30358afcc9fb8aa74307db3046f5187f9fb89fb37064cdde906e062ebf36 https://github.com/llvm/llvm-project/releases/download/llvmorg-18.1.8/clang+llvm-18.1.8-x86_64-linux-gnu-ubuntu-18.04.tar.xz /llvm.tar.xz
RUN mkdir /opt/llvm && tar -xJf /llvm.tar.xz -C /opt/llvm --strip-components=1 --wildcards '*/bin/clang*' '*/bin/lld' '*/bin/ld.lld' \
    '*/bin/llvm-ar' '*/bin/opt' '*/bin/llc' '*/lib/clang/18' '*/LICENSE*' ; rm /llvm.tar.xz; test -x /opt/llvm/bin/clang-18 \
  && echo "--gcc-install-dir=$(dirname "$(gcc -print-libgcc-file-name)")" >/opt/llvm/bin/clang.cfg \
  && cp /opt/llvm/bin/clang.cfg /opt/llvm/bin/clang++.cfg
# the checks of memory that Ubuntu's GCC puts into C and C++ code unasked, for Tesseract
RUN mkdir /opt/hardened && for name in gcc g++ cc c++; do \
    printf '#!/bin/sh\nexec %s -fPIE -fstack-protector-strong -fstack-clash-protection -fcf-protection -Wp,-U_FORTIFY_SOURCE,-D_FORTIFY_SOURCE=2 "$@"\n' \
      "$(command -v $name)" >/opt/hardened/$name && chmod +x /opt/hardened/$name; done
ENV PATH=/opt/hardened:/opt/llvm/bin:$PATH
