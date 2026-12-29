#!/usr/bin/env python3
"""Writes tables.blood: the Unicode data Blood's std lacks, and LiteParse's glyph names.

usage: scripts/gen_tables.py path/to/liteparse > src/text/tables.blood

Needs rustc: numbers and letter case follow the Unicode version of Rust's own character tests,
which LiteParse uses. The rest follows Python's.
"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unicodedata

# Prints each character that a table must hold, by the table's first letter. Blood's std has the
# rest of the letters with a case, by their other form.
RUST = """
fn main() {
    for c in (128..0x110000).filter_map(char::from_u32) {
        let has_lower = c.to_lowercase().next() != Some(c);
        // ß becomes SS, which is no form of one character
        let has_upper = c.to_uppercase().count() == 1 && c.to_uppercase().next() != Some(c);
        if c.is_numeric() { println!("N {}", c as u32) }
        if c.is_uppercase() && !has_lower { println!("U {}", c as u32) }
        if c.is_lowercase() && (has_lower || !has_upper) { println!("L {}", c as u32) }
        if has_lower && !c.is_uppercase() { println!("T {}", c as u32) }
        if c.to_uppercase().count() > 1 {
            let all: Vec<String> = c.to_uppercase().map(|u| (u as u32).to_string()).collect();
            println!("W {} {}", c as u32, all.join(" "))
        }
        // whether a capital sigma ends a word: it looks past these, on to a letter with a case
        let sigma = |s: String| s.to_lowercase().ends_with('ς');
        if sigma(format!("A{c}Σ")) && !sigma(format!("{c}Σ")) { println!("I {}", c as u32) }
    }
}
"""


def rust_sets():
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "chars.rs").write_text(RUST)
        subprocess.run(["rustc", "-O", "chars.rs"], cwd=d, check=True)
        out = subprocess.run(["./chars"], cwd=d, check=True, capture_output=True, text=True).stdout
    sets = {k: set() for k in "NULTWI"}
    for line in out.splitlines():
        numbers = tuple(map(int, line[2:].split()))
        sets[line[0]].add(numbers if line[0] == "W" else numbers[0])
    return sets


def ranges(test):
    out, start = [], None
    for c in range(0x110001):
        hit = c < 0x110000 and test(c)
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
table("MARKS", "First and last of each run of combining marks (general category M).", ranges(lambda c: unicodedata.category(chr(c))[0] == "M"))
sets = rust_sets()
table("NUMBERS", "First and last of each run of numeric characters above ASCII.", ranges(lambda c: c in sets["N"]))
table("UPPER_ONLY", "The same for uppercase letters without a lowercase form.", ranges(lambda c: c in sets["U"]))
table("LOWER_ONLY", "The same for lowercase letters without an uppercase form.", ranges(lambda c: c in sets["L"]))
table("TITLE_CASE", "The same for letters with a lowercase form that are not uppercase, such as \u01c5.", ranges(lambda c: c in sets["T"]))
long = [(w + (0, 0))[:4] for w in sorted(sets["W"])]
table("LONG_CAPITALS", "Letters whose uppercase form is longer than a character, each with its two or three (or 0).", long)
table("CASE_IGNORABLE", "The same for characters that do not end a word for a capital sigma, which has another lowercase form there.", ranges(lambda c: c in sets["I"]))
blob("AGL", "LiteParse's subset of the Adobe Glyph List: `name=code points`, sorted.", [f"{n}={hexes(t)}" for n, t in names])
blob("LIGATURE_LETTERS", "The letters each Arabic or Hebrew presentation ligature stands for (NFKC).", sorted(hexes(l) for l in letters if len(l) > 1))


def plain(c):
    """The letters a character stands for, without marks or controls."""
    return "".join(x for x in unicodedata.normalize("NFKC", chr(c)) if unicodedata.category(x)[0] not in "M" and unicodedata.category(x) != "Cc")


folds = [*range(0xA0, 0x100), *range(0x0590, 0x0800), *range(0x08A0, 0x0900), *range(0x2000, 0x2070), *forms]
folds = [c for c in sorted(set(folds)) if unicodedata.category(chr(c))[0] not in "MC" and plain(c) != chr(c)]
blob("PLAIN_LETTERS", "What the characters of right-to-left text stand for (NFKC, without marks): `character=letters`.", [f"{c:04X}={hexes(plain(c))}" for c in folds])
