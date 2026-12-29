#!/usr/bin/env python3
"""Writes bidi_tables.blood: the bidirectional classes and the brackets of Unicode, as the Rust crate unicode-bidi has them.

usage: scripts/gen_bidi_tables.py path/to/unicode-bidi-0.3.18/src/char_data/tables.rs > src/text/bidi_tables.blood
"""
import re
import sys

CLASSES = "L R AL EN ES ET AN CS NSM BN B S WS ON LRE LRO RLE RLO PDF LRI RLI FSI PDI".split()


def table(name, numbers, width):
    rows = [numbers[i:i + width] for i in range(0, len(numbers), width)]
    body = "\n".join("    " + " ".join(f"0x{n:X}," for n in row) for row in rows)
    return f"const {name}: [u32; {len(numbers)}] = [\n{body}\n]"


def main():
    source = open(sys.argv[1]).read()
    char = r"'\\u\{([0-9a-f]+)\}'"
    classes = source[source.index("bidi_class_table"):source.index("bidi_pairs_table")]
    runs = []
    for first, last, name in re.findall(rf"\({char},\s*{char},\s*(\w+)\)", classes):
        first, last, code = int(first, 16), int(last, 16), CLASSES.index(name)
        if code == 0:
            continue
        if runs and runs[-1][1] + 1 == first and runs[-1][2] == code:
            runs[-1][1] = last
        else:
            runs.append([first, last, code])
    pairs = source[source.index("bidi_pairs_table"):]
    brackets = []
    for opening, closing, same in re.findall(rf"\({char},\s*{char},\s*(?:None|Some\({char}\))\)", pairs):
        brackets += [int(opening, 16), int(closing, 16), int(same or opening, 16)]
    print("/// Written by scripts/gen_bidi_tables.py; edit that instead.\nnamespace bloodparse;\n")
    for code, name in enumerate(CLASSES):
        print(f"const BIDI_{name}: u32 = {code}")
    print("\n/// First, last and class of each run of characters that aren't of class L.")
    print(table("BIDI_CLASSES", [n for run in runs for n in run], 12))
    print("\n/// Each pair of brackets: the opening one, the closing one, and the opening one it counts as.")
    print(table("BIDI_BRACKETS", brackets, 12))


main()
