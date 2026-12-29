#!/usr/bin/env python3
"""Writes standard_fonts.blood: names, advances and boxes of the glyphs of the fonts that PDFium has in itself, which it takes
for a font whose program isn't in the PDF.

usage: scripts/gen_standard_fonts.py path/to/pdfium/core/fxge/fontdata/chromefontdata > src/reader/standard_fonts.blood

Needs freetype-py (pip install freetype-py), as PDFium also asks FreeType. The names that CFF fonts take for granted come from
font_names.blood beside the output.
"""
import io
import pathlib
import re
import sys

import freetype

# In the order of PDFium's CFX_StandardFont::Index, and then its two fonts for all other names
FONTS = """FoxitFixed FoxitFixedBold FoxitFixedBoldItalic FoxitFixedItalic FoxitSans FoxitSansBold FoxitSansBoldItalic
FoxitSansItalic FoxitSerif FoxitSerifBold FoxitSerifBoldItalic FoxitSerifItalic FoxitSymbol FoxitDingbats FoxitSansMM
FoxitSerifMM""".split()
LOAD = freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_IGNORE_GLOBAL_ADVANCE_WIDTH


def standard_names():
    source = (pathlib.Path(__file__).parent.parent / "src/reader/font_names.blood").read_text()
    body = source[source.index("const CFF_NAMES"):]
    return re.findall(r'"([^"]+)"', body[:body.index("\n]")])


def open_font(folder, name):
    source = (folder / f"{name}.cpp").read_text()
    data = bytes(int(b, 16) for b in re.findall(r"0x([0-9a-fA-F]+)", source[source.index("{{"):]))
    return freetype.Face(io.BytesIO(data))


def by_map(face, index):
    face.set_charmap(face.charmaps[index])
    return dict(face.get_chars())


def table(doc, name, kind, numbers):
    lines = "".join(f"/// {line}\n" for line in doc.split("\n"))
    print(f"\n{lines}const {name}: [{kind}; {len(numbers)}] = [")
    line = "   "
    for i, n in enumerate(numbers):
        item = f" {n}" + ("," if i + 1 < len(numbers) else "")
        if len(line) + len(item) > 120:
            print(line)
            line = "   "
        line += item
    print(line + "\n]")


def main():
    folder = pathlib.Path(sys.argv[1])
    known = standard_names()
    extra, extra_ends = "", []
    extras, lists, list_starts, measures, rows = {}, [], {}, [], []
    mm_codes = None
    glyphs = 0
    for name in FONTS:
        face = open_font(folder, name)
        assert face.units_per_EM == 1000 and face.has_glyph_names
        numbers = []
        for i in range(face.num_glyphs):
            glyph = face.get_glyph_name(i).decode()
            if glyph in known:
                numbers.append(known.index(glyph))
                continue
            if glyph not in extras:
                extras[glyph] = len(known) + len(extras)
                extra += glyph
                extra_ends.append(len(extra))
            numbers.append(extras[glyph])
        assert len(set(numbers)) == len(numbers)
        if tuple(numbers) not in list_starts:
            list_starts[tuple(numbers)] = len(lists)
            lists += numbers
        # A map by Unicode, which font_program.blood makes from the names, and one by code
        maps = [(m.platform_id, m.encoding_id) for m in face.charmaps]
        if "MM" in name:
            assert maps == [(3, 1), (7, 2)]
            codes = by_map(face, 1)
            assert mm_codes in (None, codes)
            mm_codes = codes
        else:
            assert maps == [(3, 1), (7, 0)]
        for i in range(face.num_glyphs):
            face.load_glyph(i, LOAD)
            m = face.glyph.metrics
            measures += [m.horiAdvance, m.horiBearingX, m.horiBearingY - m.height, m.horiBearingX + m.width, m.horiBearingY]
        box = face.bbox
        rows.append((glyphs, face.num_glyphs, list_starts[tuple(numbers)], face.ascender, face.descender,
                     box.xMin, box.yMin, box.xMax, box.yMax))
        glyphs += face.num_glyphs
    print("/// Written by scripts/gen_standard_fonts.py from the fonts in PDFium (NOTICE has the license); edit that instead.")
    print("namespace bloodparse;")
    table("The fonts in PDFium's order, the two for other names last. Each has nine numbers: its first glyph in\n"
          "`BUILT_IN_MEASURES`, how many it has, where its names start in `BUILT_IN_NAMES`, its ascender and descender, and its box.",
          "BUILT_IN_FONTS", "i32", [n for row in rows for n in row])
    table("The names of the glyphs. Below 391 they are places in `CFF_NAMES`, and from there on in\n"
          "`MORE_BUILT_IN_NAMES`. Fonts with the same glyphs share a list.", "BUILT_IN_NAMES", "u16", lists)
    print("\n/// Names that `CFF_NAMES` lacks, one after another.")
    print(f'const MORE_BUILT_IN_NAMES: str = "{extra}"')
    table("Where each of them ends.", "MORE_BUILT_IN_NAME_ENDS", "u16", extra_ends)
    table("The glyphs by code of the last two fonts. The others have Adobe's StandardEncoding.",
          "GENERIC_FONT_CODES", "u8", [mm_codes.get(c, 0) for c in range(256)])
    table("The advance of each glyph, and its box: left, bottom, right and top, in thousandths of the size.",
          "BUILT_IN_MEASURES", "i16", measures)


main()
