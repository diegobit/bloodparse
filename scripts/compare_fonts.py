#!/usr/bin/env python3
"""Compare what our own PDF reader finds in fonts with one byte per code with PDFium's answers (`bp dump --fonts`).

Takes PDFs and folders of them; without any, those in fixtures. For each font it asks PDFium for all 256 codes: the width, the
glyph and its name, and from a page made up in memory that shows every code twice, far from the others, the characters and the
box. A font that our reader leaves is no failure: the summary says how many there are and why.
    -v          shows every difference, not only the first three of each font
    --jobs N    how many files are read at once, else as many as there are processors"""
import argparse, collections, concurrent.futures, ctypes as C, json, os, pathlib, re, subprocess, sys, unicodedata, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIGATURES = {0xFB00: "ff", 0xFB01: "fi", 0xFB02: "fl", 0xFB03: "ffi", 0xFB04: "ffl", 0xFB05: "\u017Ft", 0xFB06: "st"}


def runs_left(text):
    """Whether the text page may turn the characters around. Marks of Hebrew and Arabic go with the letters beside them."""
    return any(0x590 <= u <= 0x8FF or u < 0x110000 and unicodedata.bidirectional(chr(u)) in ("R", "AL", "AN") for u in text)


class Char(C.Structure):
    _fields_ = [("object", C.c_void_p), ("left", C.c_double), ("right", C.c_double), ("bottom", C.c_double), ("top", C.c_double),
                ("loose", C.c_float * 4), ("size", C.c_float), ("unicode", C.c_uint), ("code", C.c_uint), ("kind", C.c_int), ("mode", C.c_int)]


def open_pdfium():
    name = "libpdfium.dylib" if sys.platform == "darwin" else "libpdfium.so"
    p = C.CDLL(str(ROOT / "vendor/lib" / name))
    for f in ("FPDF_LoadMemDocument64", "FPDF_LoadPage", "FPDFText_LoadPage", "FPDFPage_GetObject", "FPDFTextObj_GetFont"):
        getattr(p, f).restype = C.c_void_p
    for f in ("FPDFFont_GetBaseFontName", "FPDFFont_GetCharGlyphName", "FPDFFont_GetEncoding", "FPDFText_GetFontInfo"):
        getattr(p, f).restype = C.c_ulong
    p.FPDF_InitLibrary()
    return p


def add_pages(data, fonts):
    """The file with other pages: one for each font, which shows each code twice."""
    first = max([int(n) for n in re.findall(rb"/Size\s+(\d+)", data)] + [int(n) + 1 for n in re.findall(rb"(\d+)\s+\d+\s+obj\b", data) if len(n) < 8] + [max(fonts) + 1])
    start = int(re.findall(rb"startxref\s+(\d+)", data)[-1])
    out = bytearray(data + b"\n")
    places = []

    def add(body):
        places.append(len(out))
        out.extend(b"%d 0 obj%s\nendobj\n" % (first + len(places) - 1, body))

    kids = b" ".join(b"%d 0 R" % (first + 3 + i) for i in range(len(fonts)))
    add(b"<</Type/Catalog/Pages %d 0 R>>" % (first + 1))
    add(b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(fonts), kids))
    text = b"BT /F 1000 Tf " + b" ".join(b"1 0 0 1 0 %d Tm<%02x%02x>Tj" % (c * 3000, c, c) for c in range(256)) + b" ET"
    add(b"<</Length %d>>stream\n%s\nendstream" % (len(text), text))
    for n in fonts:
        add(b"<</Type/Page/Parent %d 0 R/MediaBox[0 0 600 800]/Contents %d 0 R/Resources<</Font<</F %d 0 R>>>>>>" % (first + 1, first + 2, n))
    table = len(out)
    if data[start:start + 200].lstrip().startswith(b"xref"):
        out += b"xref\n%d %d\n" % (first, len(places)) + b"".join(b"%010d 00000 n \n" % p for p in places)
        out += b"trailer<</Size %d/Root %d 0 R/Prev %d>>" % (first + len(places), first, start)
    else:
        places.append(table)
        rows = b"".join(b"\1" + p.to_bytes(4, "big") + b"\0" for p in places)
        out += b"%d 0 obj<</Type/XRef/Size %d/Root %d 0 R/Prev %d/W[1 4 1]/Index[%d %d]/Length %d>>stream\n%s\nendstream\nendobj" % (
            first + len(places) - 1, first + len(places), first, start, first, len(places), len(rows), rows)
    return bytes(out + b"\nstartxref\n%d\n%%%%EOF\n" % table)


def text_of(call, *args):
    size = call(*args, None, 0)
    if not size:
        return None
    buf = C.create_string_buffer(size)
    call(*args, buf, size)
    return buf.raw[:size - 1].decode("utf-8", "replace")


def wanted_text(text, code):
    """What the text page makes of a code's characters: ligatures come apart, and some characters are dropped."""
    out = []
    for u in text or [code]:
        out += [ord(c) for c in LIGATURES[u]] if u in LIGATURES else [u]
    return out


def at_1000(units):
    """An ascent or descent as PDFium works it out for size 1000, which rounds large ones."""
    return C.c_float(C.c_float(C.c_float(units).value * 1000).value / 1000).value


def compare(p, page, own, note):
    """Notes where PDFium's font differs from ours."""
    text = C.c_void_p(p.FPDFText_LoadPage(page))
    objects = [C.c_void_p(p.FPDFPage_GetObject(page, i)) for i in range(256)]
    if not objects[0].value or p.FPDFPage_CountObjects(page) != 256:
        note("page", p.FPDFPage_CountObjects(page), 256)
        return 0, 0
    font = C.c_void_p(p.FPDFTextObj_GetFont(objects[0]))
    kinds = {1: "Type1", 2: "TrueType", 3: "Type0", 4: "Type3", 5: "CidType0", 6: "CidType2"}
    both = lambda what, theirs, ours: theirs == ours or note(what, theirs, ours)
    both("base name", text_of(p.FPDFFont_GetBaseFontName, font) or "", own["base_name"])
    both("kind", kinds.get(p.FPDFFont_GetType(font)), own["kind"].split(".")[-1])
    both("embedded", p.FPDFFont_GetIsEmbedded(font), int(own["embedded"]))
    both("encoding", text_of(p.FPDFFont_GetEncoding, font) or "", own["encoding"])
    both("has ToUnicode", p.FPDFFont_HasToUnicode(font), int(own["has_to_unicode"]))
    value = C.c_float()
    p.FPDFFont_GetAscent(font, C.c_float(1000), C.byref(value))
    both("ascent", value.value, at_1000(own["ascent"]))
    p.FPDFFont_GetDescent(font, C.c_float(1000), C.byref(value))
    both("descent", value.value, at_1000(own["descent"]))
    if own["program"] is not None:
        size = C.c_size_t()
        p.FPDFFont_GetFontData(font, None, 0, C.byref(size))
        buf = C.create_string_buffer(size.value)
        p.FPDFFont_GetFontData(font, buf, size, C.byref(size))
        both("program", zlib.crc32(buf.raw), own["program"])

    count = p.FPDFText_CountChars(text)
    chars = (Char * max(count, 1))()
    if count > 0:
        p.FPDFText_GetCharInfoBatch(text, 0, count, chars)
    shown = collections.defaultdict(list)
    for i in range(count):
        if chars[i].object and chars[i].kind != 1:
            shown[chars[i].object].append((i, chars[i]))
    if shown:
        i = next(iter(shown.values()))[0][0]
        flags = C.c_int()
        p.FPDFText_GetFontInfo(text, i, None, 0, C.byref(flags))
        both("flags", flags.value, own["flags"])
        both("weight", p.FPDFText_GetFontWeight(text, i), own["weight"])
    unseen = left = 0
    for code, line in enumerate(own["codes"]):
        if line["is_left"]:
            left += 1
            continue
        what = f"code {code:#04x} "
        p.FPDFFont_GetGlyphWidthFromCharCode(font, code, C.c_float(1000), C.byref(value))
        both(what + "width", value.value, line["width"])
        both(what + "glyph", p.FPDFFont_GetCharGlyphIndex(font, code), line["glyph"])
        both(what + "name", text_of(p.FPDFFont_GetCharGlyphName, font, code), line["name"])
        l, b, r, t = (C.c_float() for _ in range(4))
        p.FPDFPageObj_GetBounds(objects[code], C.byref(l), C.byref(b), C.byref(r), C.byref(t))
        y = code * 3000
        a = line["bounds"]
        both(what + "box", [l.value, b.value - y, r.value - line["width"], t.value - y],
             # PDFium starts to measure from these numbers
             [min(a[0], a[2], 10000), min(a[1], a[3], 10000), max(a[0], a[2], -10000 - line["width"]), max(a[1], a[3], -10000)])
        got = shown.get(objects[code].value)
        if not got:
            unseen += 1
            continue
        # a hyphen at the end of a line has the kind 3
        theirs = [(line["text"] or [code])[0] if c.kind == 3 else c.unicode for _, c in got]
        ours = wanted_text(line["text"], code)
        turned = runs_left(line["text"])
        if turned:
            theirs, ours = sorted(theirs), sorted(ours)
        # kind 4 is for characters that the text page took apart or turned around
        changes = got[0][1].kind == 4 and not (line["text"] and set(line["text"]) <= set(LIGATURES))
        if changes:
            unseen += 1
        elif theirs not in (ours, sorted(ours + ours) if turned else ours + ours):
            note(what + "text", theirs, ours)
        if not changes and (got[0][1].kind == 2) != (not line["text"] and code > 0):
            note(what + "kind", got[0][1].kind, line["text"])
        # the second character comes first in text that runs to the left
        c = min((c for _, c in got), key=lambda c: c.left) if turned else got[0][1]
        w = [a[0], a[1], a[2] if abs(a[2] - a[0]) >= 0.01 else a[0] + line["width"], a[3] if a[3] != a[1] else a[1] + 1]
        box = [min(w[0], w[2]), min(w[1], w[3]), max(w[0], w[2]), max(w[1], w[3])]
        both(what + "character's box", [c.left, c.bottom - y, c.right, c.top - y], box)
        if own["line_top"] != own["line_bottom"]:
            line_box = [0, min(own["line_top"], own["line_bottom"]), line["width"], max(own["line_top"], own["line_bottom"])]
            # an empty box adds nothing
            if box[0] < box[2] and box[1] < box[3]:
                line_box = [f(x, z) for f, x, z in zip((min, min, max, max), line_box, box)]
            both(what + "line's box", [c.loose[0], c.loose[3] - y, c.loose[2], c.loose[1] - y], line_box)
    p.FPDFText_ClosePage(text)
    return unseen, left


def read(path):
    """The fonts that were left, by reason, those compared, codes whose characters weren't seen, and the differences."""
    env = {**os.environ, "LD_LIBRARY_PATH": str(ROOT / "vendor/lib"), "DYLD_LIBRARY_PATH": str(ROOT / "vendor/lib")}
    run = subprocess.run([ROOT / "bp", "dump", "--fonts", path], capture_output=True, env=env, timeout=300)
    if run.returncode:
        return collections.Counter(), 0, 0, [(0, f"exit {run.returncode}: {run.stderr.decode(errors='replace')[-300:]}")]
    fonts = [json.loads(line) for line in run.stdout.splitlines()]
    left = collections.Counter(f["refusal"].split(".")[-1] for f in fonts if f["refusal"])
    fonts = [f for f in fonts if not f["refusal"] and not f["two_bytes"]]
    if not fonts:
        return left, 0, 0, []
    data = path.read_bytes()
    if b"/Encrypt" in data:
        # PDFium would decrypt the added commands, which aren't encrypted. compare_readers.py reads the file's own pages
        left["encrypted file"] = len(fonts)
        return left, 0, 0, []
    p = open_pdfium()
    try:
        data = add_pages(data, [f["object"] for f in fonts])
    except (IndexError, ValueError) as e:
        return left, 0, 0, [(0, f"can't add pages: {e}")]
    doc = C.c_void_p(p.FPDF_LoadMemDocument64(data, C.c_size_t(len(data)), None))
    if not doc.value or p.FPDF_GetPageCount(doc) != len(fonts):
        return left, 0, 0, [(0, "PDFium doesn't open the file with the added pages")]
    differences, unseen, skipped = [], 0, 0
    for i, own in enumerate(fonts):
        page = C.c_void_p(p.FPDF_LoadPage(doc, i))
        label = f"object {own['object']} {own['kind']} {own['base_name']}"
        counts = compare(p, page, own, lambda what, theirs, ours: differences.append((own["object"], f"{label}: {what}: PDFium {theirs}, ours {ours}")))
        unseen += counts[0]
        skipped += counts[1]
        p.FPDF_ClosePage(page)
    if skipped:
        left["codes alone"] = skipped
    return left, len(fonts), unseen, differences


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=pathlib.Path, default=[ROOT / "fixtures"])
    parser.add_argument("-v", action="store_true")
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    options = parser.parse_args()
    files = []
    for path in options.paths:
        files += sorted(f for f in path.rglob("*") if f.suffix.lower() == ".pdf" and f.is_file()) if path.is_dir() else [path]
    left, same, unseen, failed = collections.Counter(), 0, 0, 0
    with concurrent.futures.ProcessPoolExecutor(options.jobs) as pool:
        jobs = [pool.submit(read, f) for f in files]
        for path, job in zip(files, jobs):
            try:
                reasons, count, hidden, differences = job.result()
            except Exception as e:
                reasons, count, hidden, differences = collections.Counter(), 0, 0, [(0, f"{type(e).__name__}: {e}")]
            left += reasons
            unseen += hidden
            wrong = collections.Counter(n for n, _ in differences)
            same += count - len([n for n in wrong if n])
            failed += len(wrong)
            told = collections.Counter()
            for n, line in differences:
                told[n] += 1
                if options.v or told[n] <= 3:
                    print(f"{path}: {line}")
    print(f"{same} fonts are the same, {failed} differ; left to PDFium: {dict(left.most_common()) or 'none'}; "
          f"{unseen} codes have no width or characters that the text page changes, so these weren't compared")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
