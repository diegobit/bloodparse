#!/usr/bin/env python3
"""Writes src/reader/asian_letters.blood, the characters that the glyph numbers of Adobe's Chinese, Japanese and Korean sets
stand for in PDFium, out of the Adobe-*-UCS2_*.inc files in its core/fpdfapi/cmaps.

    scripts/gen_asian_letters.py PDFIUM
"""
import base64
import pathlib
import re
import struct
import sys
import textwrap
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAPS = pathlib.Path(sys.argv[1]) / "core/fpdfapi/cmaps"

out = ["""/// The characters that glyph numbers of Adobe's Chinese, Japanese and Korean sets stand for in PDFium. Each list is packed:
/// the differences from one to the next as 16 bits, low byte first, deflated and as base64. Written by
/// scripts/gen_asian_letters.py.
namespace bloodparse;
"""]
for name in ("GB1", "CNS1", "Japan1", "Korea1"):
    source, = (MAPS / name).glob("Adobe-*-UCS2_*.inc")
    text = source.read_text()
    letters = [int(n, 16) for n in re.findall(r"0x([0-9a-fA-F]+)", text[text.index("{"):])]
    steps = [(c - before) & 0xFFFF for before, c in zip([0] + letters, letters)]
    packer = zlib.compressobj(9, wbits=-15)
    packed = packer.compress(struct.pack(f"<{len(steps)}H", *steps)) + packer.flush()
    lines = textwrap.wrap(base64.b64encode(packed).decode(), 120)
    out.append(f"const {name.upper()}_COUNT: u64 = {len(letters)}")
    out.append(f"const {name.upper()}_LETTERS: [str; {len(lines)}] = [")
    out.append(",\n".join(f'    "{line}"' for line in lines) + "\n]\n")
(ROOT / "src/reader/asian_letters.blood").write_text("\n".join(out))
