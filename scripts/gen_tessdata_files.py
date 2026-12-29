#!/usr/bin/env python3
"""Writes tessdata_files.blood: which languages Tesseract's best data has, and the hash of each file.

usage: scripts/gen_tessdata_files.py CLONE > src/ocr/tessdata_files.blood
CLONE is a clone of https://github.com/tesseract-ocr/tessdata_best; one without the files will do:
git clone --filter=blob:none --no-checkout https://github.com/tesseract-ocr/tessdata_best"""
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", "-C", sys.argv[1], *args], check=True, capture_output=True, text=True).stdout


if len(sys.argv) != 2:
    sys.exit(__doc__)
print(f"""/// The language data for Tesseract that can be downloaded. Written by scripts/gen_tessdata_files.py.
namespace bloodparse;

/// The commit of https://github.com/tesseract-ocr/tessdata_best that the files are from.
const TESSDATA_COMMIT: str = "{git("rev-parse", "HEAD").strip()}"
""")
rows = []
for line in git("ls-tree", "-r", "HEAD").splitlines():
    (_, _, sha), name = line.split("\t")[0].split(), line.split("\t")[1]
    if name.endswith(".traineddata"):
        rows.append(f'    ("{name.removesuffix(".traineddata")}", "{sha}")')
print(f"""/// Each language, with the hash that Git has of its file: the SHA-1 of "blob ", its length, a zero and its bytes.
const TESSDATA_FILES: [(str, str); {len(rows)}] = [""")
print("\n".join(rows))
print("]")
