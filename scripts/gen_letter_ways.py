#!/usr/bin/env python3
"""Writes src/reader/letter_ways.blood, which way characters run and what PDFium makes of them in right-to-left text, out of
its core/fxcrt/fx_ucddata.inc, core/fxcrt/fx_unicode.cpp and core/fpdftext/unicodenormalizationdata.cpp.

    scripts/gen_letter_ways.py PDFIUM
"""
import itertools
import pathlib
import re
import sys
import textwrap

ROOT = pathlib.Path(__file__).resolve().parent.parent
PDFIUM = pathlib.Path(sys.argv[1])

# fx_bidi.cpp's four directions
WAYS = {"kL": 1, "kR": 3, "kAL": 3} | dict.fromkeys(("kAN", "kEN", "kNSM", "kCS", "kES", "kET", "kBN"), 2)


def numbers(text):
    return [int(n, 16) for n in re.findall(r"0x([0-9a-fA-F]+)", text)]


def wrapped(items):
    return textwrap.fill(", ".join(items), 120, initial_indent="    ", subsequent_indent="    ")


properties = re.findall(r"CHARPROP____\((\w+), \w+, (\w+), \w+\)", (PDFIUM / "core/fxcrt/fx_ucddata.inc").read_text())
unicode = (PDFIUM / "core/fxcrt/fx_unicode.cpp").read_text()
mirrors = numbers(re.search(r"kFXTextLayoutBidiMirror = .*?\{(.*?)\}", unicode, re.S)[1])
source = (PDFIUM / "core/fpdftext/unicodenormalizationdata.cpp").read_text()
normal, map1, map2, map3, map4 = (
    numbers(re.search(rf"kUnicodeDataNormalization{name} = \{{(.*?)\}};", source, re.S)[1])
    for name in ("", "Map1", "Map2", "Map3", "Map4"))
if len(properties) != 0x10000 or len(normal) != 0x10000:
    sys.exit(f"found {len(properties)} and {len(normal)} characters in {PDFIUM}")


def mirrored(c):
    i = int(properties[c][0].rstrip("u"), 0)
    return c if i == 0x1FF else mirrors[i]


def normalized(c):
    """PDFium's GetUnicodeNormalization."""
    found = normal[c]
    if not found:
        return [c]
    if found >= 0x8000:
        return [map1[found - 0x8000]]
    kind, letters = found >> 12, (map2, map3, map4)[(found >> 12) - 2][found & 0xFFF:]
    return letters[1:1 + letters[0]] if kind == 4 else letters[:kind]


ways = [WAYS.get(p[1], 0) for p in properties]
starts, at = [], 0
for way, group in itertools.groupby(ways):
    starts.append(f"0x{at * 4 + way:X}")
    at += len(list(group))

turns, pieces = [], []
for c in range(0x10000):
    if ways[c] not in (0, 3):
        continue
    turned = normalized(mirrored(c))
    if len(turned) == 1 and turned != [c]:
        turns.append(f"(0x{c:X}, 0x{turned[0]:X}, 0)")
    elif len(turned) > 1:
        turns.append(f"(0x{c:X}, {len(pieces)}, {len(turned)})")
        pieces += [f"0x{t:X}" for t in turned]

(ROOT / "src/reader/letter_ways.blood").write_text(f"""\
/// Which way characters run in PDFium, and what it makes of them in right-to-left text. Written by scripts/gen_letter_ways.py.
namespace bloodparse;

/// Where characters start to run another way: 4 times the character, and 0 for either way, 1 for left to right, 2 for
/// digits and the like, or 3 for right to left.
const LETTER_WAYS: [u32; {len(starts)}] = [
{wrapped(starts)}
]

/// What a character with way 0 or 3 becomes in right-to-left text, its mirror image or what it is a form of: a character and
/// 0, or where its characters start in `TURNED_PIECES` and how many they are.
const TURNED_LETTERS: [(u16, u16, u8); {len(turns)}] = [
{wrapped(turns)}
]

const TURNED_PIECES: [u16; {len(pieces)}] = [
{wrapped(pieces)}
]
""")
