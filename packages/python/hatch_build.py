"""Marks the wheel as one for Linux on x86-64, with the glibc that the program in it needs."""

import re
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        engine = Path(self.root, "bloodparse", "engine")
        glibc = 0
        for name in ("bloodparse", "libpdfium.so"):
            file = engine / name
            if not file.exists():
                raise FileNotFoundError(f"{file} is missing: run scripts/build_packages.sh")
            glibc = max(glibc, *(int(minor) for minor in re.findall(rb"GLIBC_2\.(\d+)", file.read_bytes())))
        build_data["pure_python"] = False
        build_data["tag"] = f"py3-none-manylinux_2_{glibc}_x86_64"
