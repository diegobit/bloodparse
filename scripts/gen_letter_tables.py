#!/usr/bin/env python3
"""Writes letter_tables.blood: which characters are letters and digits to PDFium, as the ICU inside it has them.

usage: scripts/gen_letter_tables.py > src/reader/letter_tables.blood
It asks PDFium itself, which joins a word across two lines when a letter comes before the hyphen that ends the first one,
and a letter or digit begins the second one. So it makes PDFs with each character in these places, and reads them."""
import ctypes
import sys
import tempfile
from ctypes import c_char_p, c_double, c_int, c_void_p
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PER_PAGE = 250
# after plane 3 come marks and private characters, of which none is a letter
LAST = 0x3FFFF
LINE = 20


def pdf(chars):
    """A page for each 250 characters X, with four lines for each: "X-" and "b", then "b-" and "X"."""
    objects = [b"", b""]

    def add(text):
        objects.append(text.encode())
        return len(objects)

    def stream(text):
        return add(f"<</Length {len(text)}>>stream\n{text}\nendstream")

    pages = []
    height = page_height()
    for start in range(0, len(chars), PER_PAGE):
        part = chars[start:start + PER_PAGE]
        names = " ".join(f"/u{c:05X}" if c > 0xFFFF else f"/uni{c:04X}" for c in part)
        last = len(part) + 2
        font = add("<</Type/Font/Subtype/Type1/BaseFont/Helvetica/FirstChar 1/LastChar "
                   f"{last}/Widths[{'500 ' * last}]/Encoding<</Differences[1/hyphen/b {names}]>>>>")
        # a line over the whole width tells PDFium that lines go across
        show = [f"BT /F 10 Tf 1 0 0 1 0 {height - 30} Tm <{'02' * 119}> Tj"]
        for i in range(len(part)):
            for k, text in enumerate((f"02{i + 3:02X}01", "02", "0201", f"{i + 3:02X}02")):
                show.append(f"1 0 0 1 50 {height - 50 - LINE * (4 * i + k)} Tm <{text}> Tj")
        content = stream("\n".join(show) + " ET")
        pages.append(add(f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 {height}]/Resources<</Font<</F {font} 0 R>>>>"
                         f"/Contents {content} 0 R>>"))
    objects[0] = b"<</Type/Catalog/Pages 2 0 R>>"
    objects[1] = f"<</Type/Pages/Count {len(pages)}/Kids[{' '.join(f'{p} 0 R' for p in pages)}]>>".encode()
    out, places = bytearray(b"%PDF-1.7\n"), []
    for i, body in enumerate(objects):
        places.append(len(out))
        out += b"%d 0 obj\n%b\nendobj\n" % (i + 1, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % p for p in places)
    out += b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref)
    return bytes(out)


def page_height():
    return PER_PAGE * 4 * LINE + 100


def load_pdfium():
    lib = ctypes.CDLL(str(ROOT / "vendor/lib" / ("libpdfium.dylib" if sys.platform == "darwin" else "libpdfium.so")))
    numbers = ctypes.POINTER(c_double)
    for name, result, *arguments in (
        ("FPDF_LoadDocument", c_void_p, c_char_p, c_char_p), ("FPDF_LoadPage", c_void_p, c_void_p, c_int),
        ("FPDF_GetPageCount", c_int, c_void_p), ("FPDFText_LoadPage", c_void_p, c_void_p),
        ("FPDFText_CountChars", c_int, c_void_p), ("FPDFText_IsHyphen", c_int, c_void_p, c_int),
        ("FPDFText_GetCharOrigin", c_int, c_void_p, c_int, numbers, numbers), ("FPDFText_ClosePage", None, c_void_p),
        ("FPDF_ClosePage", None, c_void_p), ("FPDF_CloseDocument", None, c_void_p),
    ):
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    lib.FPDF_InitLibrary()
    return lib


def ask(lib, chars):
    """The characters that PDFium takes for letters, and those it takes for letters or digits."""
    letters, either = set(), set()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "chars.pdf"
        path.write_bytes(pdf(chars))
        document = lib.FPDF_LoadDocument(str(path).encode(), None)
        for number in range(lib.FPDF_GetPageCount(document)):
            page = lib.FPDF_LoadPage(document, number)
            text = lib.FPDFText_LoadPage(page)
            for i in range(lib.FPDFText_CountChars(text)):
                if lib.FPDFText_IsHyphen(text, i) != 1:
                    continue
                x, y = c_double(), c_double()
                lib.FPDFText_GetCharOrigin(text, i, x, y)
                line = round((page_height() - 50 - y.value) / LINE)
                (either if line % 4 == 2 else letters).add(chars[number * PER_PAGE + line // 4])
            lib.FPDFText_ClosePage(text)
            lib.FPDF_ClosePage(page)
        lib.FPDF_CloseDocument(document)
    return letters, either


def ranges(chars):
    out = []
    for c in sorted(chars):
        if out and out[-1][1] == c - 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return out


def rows(items):
    out, line = [], "   "
    for item in items:
        if len(line) + len(item) + 2 > 120:
            out.append(line)
            line = "   "
        line += f" {item},"
    return "\n".join([*out, line.rstrip(",")])


def main():
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    lib = load_pdfium()
    letters, either = set(), set()
    for start in range(0, LAST + 1, 0x10000):
        # a glyph name can't stand for half of a pair or for 0
        chars = [c for c in range(max(start, 1), start + 0x10000) if not 0xD800 <= c < 0xE000]
        found = ask(lib, chars)
        letters |= found[0]
        either |= found[1]
    digits = sorted(either - letters)
    zeros = digits[::10]
    if not letters <= either or digits != [z + k for z in zeros for k in range(10)]:
        sys.exit("The digits don't come in rows of ten.")
    pairs = ranges(letters)
    print(f"""/// Which characters are letters and digits to PDFium (branch chromium/8193, see NOTICE), as the ICU inside it has them.
/// Written by scripts/gen_letter_tables.py.
namespace bloodparse;

/// The first and last of each row of letters: ICU's `u_isalpha`, general category L.
const LETTER_ROWS: [(u32, u32); {len(pairs)}] = [
{rows(f"(0x{a:04X}, 0x{b:04X})" for a, b in pairs)}
]

/// The zero of each row of ten digits: general category Nd, what `u_isalnum` has besides.
const DIGIT_ZEROS: [u32; {len(zeros)}] = [
{rows(f"0x{z:04X}" for z in zeros)}
]""")


if __name__ == "__main__":
    main()
