#!/usr/bin/env python3
"""Writes tables.blood: the Unicode data Blood's std lacks, and LiteParse's glyph names.

usage: scripts/gen_tables.py path/to/liteparse > tables.blood
"""
import re
import sys
import unicodedata


def ranges(test):
    out, start = [], None
    for c in range(0x110001):
        hit = c < 0x110000 and test(unicodedata.category(chr(c)))
        if hit and start is None:
            start = c
        elif not hit and start is not None:
            out.append((start, c - 1))
            start = None
    return out


def table(name, doc, pairs):
    flat = [f"0x{x:X}" for p in pairs for x in p]
    print(f"\n/// {doc}\nconst {name}: [u32; {len(flat)}] = [")
    for i in range(0, len(flat), 12):
        print("    " + ", ".join(flat[i : i + 12]) + ("," if i + 12 < len(flat) else ""))
    print("]")


def blob(name, doc, lines):
    print(f'\n/// {doc}\nconst {name}: str = """\n')
    for line in lines:
        print("    " + line)
    print('\n    """')


def hexes(text):
    return " ".join(f"{ord(c):04X}" for c in text)


src = open(sys.argv[1] + "/crates/liteparse/src/glyph_names.rs", encoding="utf-8").read()
src = src[src.index("static AGL_SUBSET") : src.index("mod tests")]
unescape = lambda s: re.sub(
    r"\\u\{([0-9A-Fa-f]+)\}|\\(.)",
    lambda m: chr(int(m[1], 16)) if m[1] else {"n": "\n", "t": "\t", "r": "\r"}.get(m[2], m[2]),
    s,
)
names = [(n, unescape(t)) for n, t in re.findall(r'\("((?:[^"\\]|\\.)*)",\s*"((?:[^"\\]|\\.)*)"\)', src)]

forms = [*range(0x0675, 0x0679), *range(0xFB1D, 0xFE00), *range(0xFE70, 0xFEFD)]
letters = {unicodedata.normalize("NFKC", chr(c)) for c in forms}

print("/// Written by scripts/gen_tables.py; edit that instead.")
print("namespace bloodparse;")
table("MARKS", "First and last of each run of combining marks (general category M).", ranges(lambda c: c[0] == "M"))
table("NUMBERS", "First and last of each run of numeric characters (general category N).", ranges(lambda c: c[0] == "N"))
blob("AGL", "LiteParse's subset of the Adobe Glyph List: `name=code points`, sorted.", [f"{n}={hexes(t)}" for n, t in names])
blob("LIGATURE_LETTERS", "The letters each Arabic or Hebrew presentation ligature stands for (NFKC).", sorted(hexes(l) for l in letters if len(l) > 1))


def plain(c):
    """The letters a character stands for, without marks or controls."""
    return "".join(x for x in unicodedata.normalize("NFKC", chr(c)) if unicodedata.category(x)[0] not in "M" and unicodedata.category(x) != "Cc")


folds = [*range(0xA0, 0x100), *range(0x0590, 0x0800), *range(0x08A0, 0x0900), *range(0x2000, 0x2070), *forms]
folds = [c for c in sorted(set(folds)) if unicodedata.category(chr(c))[0] not in "MC" and plain(c) != chr(c)]
blob("PLAIN_LETTERS", "What the characters of right-to-left text stand for (NFKC, without marks): `character=letters`.", [f"{c:04X}={hexes(plain(c))}" for c in folds])
