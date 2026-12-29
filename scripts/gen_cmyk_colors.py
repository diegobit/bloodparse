#!/usr/bin/env python3
"""Writes src/reader/cmyk_colors.blood, PDFium's table from CMYK to sRGB, out of its core/fxge/dib/cfx_cmyk_to_srgb.cpp.

    scripts/gen_cmyk_colors.py PDFIUM/core/fxge/dib/cfx_cmyk_to_srgb.cpp
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

source = pathlib.Path(sys.argv[1]).read_text()
table = source[source.index("kCMYK = {{"):source.index("}};")]
numbers = [int(n) for triple in re.findall(r"\{(\d+), (\d+), (\d+)\}", table) for n in triple]
if len(numbers) != 9**4 * 3:
    sys.exit(f"found {len(numbers)} numbers in {sys.argv[1]}")

lines = []
line = "   "
for n in numbers:
    if len(line) + len(f" {n},") > 120:
        lines.append(line)
        line = "   "
    line += f" {n},"
lines.append(line.rstrip(","))
out = f"""/// PDFium's colours for CMYK. Written by scripts/gen_cmyk_colors.py.
namespace bloodparse;

/// Red, green and blue for nine steps of each of cyan, magenta, yellow and black, the last changing first.
const CMYK_COLORS: [u8; {len(numbers)}] = [
{chr(10).join(lines)}
]
"""
(ROOT / "src/reader/cmyk_colors.blood").write_text(out)
