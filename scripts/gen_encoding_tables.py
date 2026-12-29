#!/usr/bin/env python3
"""Writes src/reader/encoding_tables.blood, the encodings of fonts with one byte per code, out of PDFium's
core/fpdfapi/font/cpdf_fontencoding.cpp and core/fpdfapi/parser/fpdf_parser_decode.cpp. The characters of the names come from
the Adobe Glyph List in font_names.blood beside it.

    scripts/gen_encoding_tables.py PDFIUM
"""
import pathlib
import re
import sys
import textwrap

ROOT = pathlib.Path(__file__).resolve().parent.parent
PDFIUM = pathlib.Path(sys.argv[1])

# our name, what to call it, PDFium's characters, PDFium's names, and the code of the first name
ENCODINGS = [
    ("WINDOWS", "WinAnsiEncoding", "kAdobeWinAnsiEncoding", "kAdobeWinAnsiEncodingNames", 32),
    ("MAC_ROMAN", "MacRomanEncoding", "kMacRomanEncoding", "kMacRomanEncodingNames", 32),
    ("MAC_EXPERT", "MacExpertEncoding", "kMacExpertEncoding", "kMacExpertEncodingNames", 32),
    ("STANDARD", "StandardEncoding", "kStandardEncoding", "kStandardEncodingNames", 32),
    ("SYMBOL", "the font Symbol's own", "kAdobeSymbolEncoding", "kAdobeSymbolEncodingNames", 32),
    ("DINGBATS", "ZapfDingbats' own", "kZapfEncoding", "kZapfEncodingNames", 32),
    ("PDF_DOC", "PDFDocEncoding", "kPDFDocEncoding", "kPDFDocEncodingNames", 24),
]

source = "".join((PDFIUM / "core/fpdfapi" / name).read_text()
                 for name in ("font/cpdf_fontencoding.cpp", "parser/fpdf_parser_decode.cpp"))
glyph_list = {name: int(letter, 16) for name, letter in re.findall(
    r"^    ([A-Za-z0-9_.]+)=([0-9A-F]+)$", (ROOT / "src/reader/font_names.blood").read_text(), re.M)}


def array(name, count, item):
    found = re.search(rf"{name}\b(?:\[[^\]]*\])?\s*=\s*\{{(.*?)\}};", source, re.S)
    items = re.findall(item, re.sub(r"//.*", "", found[1])) if found else []
    if len(items) != count:
        sys.exit(f"found {len(items)} of {count} in {name}")
    return items


def letters_of(name):
    return [int(n, 16) for n in array(name, 256, r"0x([0-9a-fA-F]+)")]


def table(comment, name, kind, items):
    body = textwrap.fill(", ".join(items), 124, initial_indent="    ", subsequent_indent="    ",
                         break_long_words=False, break_on_hyphens=False)
    return f"/// {comment}\nconst {name}: [{kind}; 256] = [\n{body}\n]\n"


def hexes(numbers):
    return ["0" if n == 0 else f"0x{n:X}" for n in numbers]


out = ["""/// The encodings of fonts with one byte per code, for font_encodings.blood. Written by scripts/gen_encoding_tables.py.
namespace bloodparse;
"""]
for name, title, their_letters, their_names, first in ENCODINGS:
    names = [""] * first + ["" if n == "nullptr" else n.strip('"')
                            for n in array(their_names, 256 - first, r'nullptr|"[^"]*"')]
    of_names = [glyph_list.get(n, 0) for n in names]
    own = letters_of(their_letters)
    out.append(table(f"The names of the glyphs of {title}, by code.", f"{name}_NAMES", "str", [f'"{n}"' for n in names]))
    out.append(table("The characters of those names.", f"{name}_NAME_LETTERS", "u16", hexes(of_names)))
    if own != of_names:
        out.append(table(f"The characters that PDFium has for {title} where no names are used.", f"{name}_LETTERS", "u16",
                         hexes(own)))
out.append(table("The characters that PDFium has for a TrueType font named Symbol.", "MS_SYMBOL_LETTERS", "u16",
                 hexes(letters_of("kMSSymbolEncoding"))))
(ROOT / "src/reader/encoding_tables.blood").write_text("\n".join(out))
