#!/usr/bin/env python3
"""Writes the licenses of resvg, of the crates it is built with and of Rust's own library, which end up in the program.

resvg_licenses.py FOLDER_OF_RESVG >FILE
"""

import json
import re
import subprocess
import sys
from pathlib import Path

NAMES = re.compile(r"(LICEN[SC]E|COPYING|UNLICENSE|COPYRIGHT|NOTICE)", re.I)


def run(*command):
    return subprocess.run(command, cwd=sys.argv[1], check=True, capture_output=True, text=True).stdout


def texts(folder):
    files = sorted(f for f in folder.iterdir() if f.is_file() and NAMES.match(f.name))
    return [f.read_text(errors="replace").strip() for f in files]


tree = run("cargo", "tree", "--locked", "-p", "resvg-capi", "-e", "normal", "--prefix", "none", "-f", "{p}")
used = {tuple(line.split()[:2]) for line in tree.splitlines() if line}
metadata = json.loads(run("cargo", "metadata", "--locked", "--format-version", "1"))
crates = {(p["name"], "v" + p["version"]): p for p in metadata["packages"]}
root = Path(metadata["workspace_root"])

users = {}  # license text to the crates with it
parts = ["resvg and the Rust crates it is built with, each with its licenses. The texts follow.", ""]
for key in sorted(used):
    crate = crates[key]
    folder = Path(crate["manifest_path"]).parent
    own = texts(folder) or (texts(root) if root in folder.parents else [])
    parts.append(f"{' '.join(key)}: {crate['license']}" + ("" if own else f" (no text in the crate; by {', '.join(crate['authors']) or crate['repository']})"))
    for text in own:
        users.setdefault(text, []).append(key[0])
    if not own:
        print(f"{' '.join(key)} has no license text", file=sys.stderr)
parts.append("Rust's standard library: MIT OR Apache-2.0, Copyright (c) The Rust Project Contributors")
for text, names in users.items():
    parts += ["", "=" * 80, ", ".join(names), "=" * 80, text]
print("\n".join(parts))
