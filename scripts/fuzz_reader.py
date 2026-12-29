#!/usr/bin/env python3
"""Changes real PDFs at random and looks for what our own PDF reader does wrong with them: ./bp stops, needs more than --timeout
seconds or --memory MB, far longer than PDFium, or gives something other than PDFium without leaving the page to it.

Takes PDFs and folders of them; without any, those in fixtures. Each seed picks a file and changes it: its bytes, the table of
contents, the numbers and names of its objects, the values in its dictionaries, the commands of its pages, its fonts and maps of
characters, all unpacked first and packed again. The same seed makes the same file as long as the folders hold the same.
    --seed N       the first seed (0)
    --count N      how many seeds (1000), or
    --minutes N    until this time is over
    --jobs N       how many are read at once (4)
    --only WAY     change files in one way only: bytes, table, objects, commands, drawing (commands, without
                   those that show text, so that a page with fonts our reader doesn't know is compared too), fonts, encrypted
                   (encrypted files, mostly what they say of that), values (those of fonts, encodings, graphics states, resources and
                   notes: null, an object that isn't there, or one of another kind), lookups (commands that look up a name, many times)
    --facts        compares also what isn't text (bp dump --page-facts)
    --known FIELDS overlooks pages where nothing else differs than these fields and the items that they change, such as angle,space_width
    --keep FOLDER  where files with a finding go, smaller ones made of them too (a new temporary folder)
    --make N       writes the file of seed N to --keep and stops
    --hostile      runs files made by hand to do harm, such as ones that unpack to a lot or draw themselves
    --times        with --hostile: how long our reader alone took for each, its memory, and how many pages it left
    --check        runs the files as they are, without a change, such as those with a finding before
A file that stops PDFium, or that PDFium takes too long for, is counted and is no finding."""
import argparse, collections, concurrent.futures, os, pathlib, random, re, resource, signal, struct, subprocess, sys, tempfile, threading, time, zlib, json

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
WAYS = ["bytes", "table", "objects", "commands", "drawing", "fonts", "encrypted", "values", "lookups"]
LARGEST = 2_000_000
# the seconds from which our time is compared with PDFium's
SLOW = 1.5

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("paths", nargs="*", type=pathlib.Path, default=[ROOT / "fixtures"])
parser.add_argument("--seed", type=int, default=0)
parser.add_argument("--count", type=int, default=1000)
parser.add_argument("--minutes", type=float)
parser.add_argument("--jobs", type=int, default=4)
parser.add_argument("--timeout", type=float, default=10)
parser.add_argument("--memory", type=int, default=2000)
parser.add_argument("--only", choices=WAYS)
parser.add_argument("--facts", action="store_true")
parser.add_argument("--known", default="")
parser.add_argument("--keep", type=pathlib.Path)
parser.add_argument("--make", type=int)
parser.add_argument("--check", action="store_true")
parser.add_argument("--hostile", action="store_true")
parser.add_argument("--times", action="store_true")
options = parser.parse_args()

files = []
for path in options.paths:
    files += sorted(p for p in path.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file()) if path.is_dir() else [path]
if not options.check:
    files = [p for p in files if p.stat().st_size <= LARGEST]
if not files and not options.hostile:
    sys.exit("no PDFs to change")
keep = options.keep or pathlib.Path(tempfile.mkdtemp(prefix="fuzz-reader-"))
keep.mkdir(parents=True, exist_ok=True)

NUMBERS = b"""0 -0 1 -1 2 3 7 255 256 65535 65536 4194303 4194304 16777215 16777216 16777217 2147483647 2147483648 4294967295 4294967296
-2147483648 -2147483649 9999999999 99999999999999999999 1e5 . - -- --5 +3 5-3 1.2.3 .5 5. -.0 0.0000000000000000000001 0.1 -0.5 1000000.5
340282350000000000000000000000000000000 999999999999999999999999999999999999999999 00000000000000000001""".split() + [b"9" * 254, b"1" * 300]
# parts of a PDF's syntax, for objects
WORDS = b"""null true false [ ] << >> ( ) < > /Type /Page /Pages /Kids /Parent /Count /Contents /Resources /Font /XObject /Subtype /Form
/Image /BBox /Matrix /Length /Filter /FlateDecode /DecodeParms /Predictor /Columns /W /DW /Widths /FirstChar /LastChar /Encoding
/Differences /ToUnicode /DescendantFonts /Identity-H /CIDToGIDMap /MediaBox /CropBox /Rotate /ExtGState /Group /S /Transparency R 0""".split()
# whole commands, for pages
COMMANDS = [c.encode() for c in """q|Q|Q Q Q|BT|ET|W n|W* n|n|h|S|f|B*|b|s|T*|0 0 m|1 1 l|9 9 90 90 re|1 0 0 1 0 0 cm|0 0 0 0 0 0 cm|-1 0 0 -1 5 5 cm
1e9 0 0 1e9 0 0 cm|99999999999 0 0 99999999999 0 0 cm|99999999999999999999999999999999999999 0 0 99999999999999999999999999999999999999 9 9 cm
.0000000001 0 0 .0000000001 0 0 cm|0 1 -1 0 0 0 Tm|1 0 0 1 72 72 Tm|0 0 0 0 0 0 Tm|3 Tr|7 Tr|8 Tr|-1 Tr|0 Tr|50 Tz|0 Tz|-100 Tz|5 Tc|-5 Tw|9999999999 Tc
12 TL|5 Ts|10 20 Td|10 20 TD|(a) Tj|() Tj|(a b) '|1 2 (c) "|[(a) -500 (b)] TJ|[(a) () 100] TJ|[-100] TJ|[] TJ|<41 42> Tj|<4> Tj|/F1 12 Tf|/F1 0 Tf|/F1 -12 Tf
/None 12 Tf|/F1 9999999 Tf|/Fm0 Do|/Im0 Do|/None Do|/GS0 gs|/None gs|/Span <</MCID 0>> BDC|/Span <</ActualText (x)>> BDC|/P BMC|EMC|EMC EMC EMC|/OC /MC0 BDC
0 g|1 0 0 rg|.1 .2 .3 .4 k|0 G|/Cs1 cs|/Pattern cs|/P0 scn|.5 sc|1 2 3 scn|/Sh0 sh|0 w|1 J|[3 2] 0 d|BI /W 1 /H 1 /BPC 8 /CS /G ID x EI|BX|EX|% note
1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18|1 2 3 4 c|1 2 3 4 5 6 c|1 2 3 4 v|1 2 3 4 y|(|[|<<|>>|]|)|<|/|/A#20B 1 Tf|true false null""".replace("\n", "|").split("|")]

# what a file says of how it is encrypted
ENCRYPTED = re.compile(rb"/Encrypt\b|/Standard\b|/StmF|/StrF|/CFM?\b|/StdCF|/AESV[23]|/V2|/[VR]\s+\d|/P\s+-?\d|/[OU]E?\s*[(<]|/Perms|/ID\s*\[|/EncryptMetadata|/Length\s+(?:40|128|256|16|32)\b")
SECRETS = b"/Standard /V /R /P /O /U /OE /UE /Perms /CF /StdCF /StmF /StrF /CFM /V2 /AESV2 /AESV3 /None /Identity /Length /EncryptMetadata true false null () <> <00>".split()
STREAM = re.compile(rb"stream(\r\n|\n|\r)")
OBJECT = re.compile(rb"(?<![0-9])(\d{1,7})\s+(\d{1,5})\s+obj\b")
FLATE = re.compile(rb"/Filter\s*(\[\s*)?/(FlateDecode|Fl)\b(?(1)\s*\])")
LENGTH = re.compile(rb"/Length\s+\d+(\s+\d+\s+R)?")
SHOWS = re.compile(rb"(?<=[\s)\]>])(?:T[jJ]|'|\")(?=[\s/\[(<]|$)")
TOKEN = re.compile(rb"\((?:\\.|[^\\()])*\)|<<|>>|<[0-9A-Fa-f\s]*>|/[^\s/<>()\[\]{}%]*|[^\s/<>()\[\]{}%]+|\s+|.", re.S)


class Object:
    """An object of a file: its text, and what its stream holds. A stream that isn't unpacked here keeps its filter in `head`."""
    def __init__(self, head, data=None, packed=False):
        self.head, self.data, self.packed = head, data, packed


def inflate(data):
    try:
        return zlib.decompressobj().decompress(data, 8_000_000)
    except zlib.error:
        return None


def objects_of(d):
    """The objects by number, those in object streams too, and the number of the catalog. Without a table of contents, so that a
    damaged file has some too."""
    found, inner = {}, []
    at = 0
    while m := OBJECT.search(d, at):
        end = d.find(b"endobj", m.end())
        end = len(d) if end < 0 else end
        s = STREAM.search(d, m.end(), end)
        if s and d[m.end():s.start()].rstrip().endswith(b">>"):
            head = d[m.end():s.start()].strip()
            said = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", head)
            stop = s.end() + int(said[1][:12]) if said else -1
            if stop < 0 or d[stop:stop + 12].strip()[:9] != b"endstream":
                stop = d.find(b"endstream", s.end())
                stop = len(d) if stop < 0 else stop
            data = d[s.end():stop]
            at = stop
            plain = inflate(data) if FLATE.search(head) and b"/DecodeParms" not in head else None
            if plain is not None:
                head = FLATE.sub(b"", head)
            o = Object(head, data if plain is None else plain, plain is not None)
            if b"/ObjStm" in head and plain is not None:
                inner.append(o)
                continue
            if b"/XRef" in head:
                found.setdefault("trailers", []).append(head)
                continue
        else:
            o = Object(d[m.end():end].strip())
            at = max(end, m.end())
        found[int(m[1])] = o
    for o in inner:
        n, first = (re.search(rb"/%s\s+(\d+)" % key, o.head) for key in (b"N", b"First"))
        if not n or not first:
            continue
        words = o.data[:int(first[1])].split()[:2 * int(n[1])]
        try:
            pairs = [(int(a), int(first[1]) + int(b)) for a, b in zip(words[::2], words[1::2])]
        except ValueError:
            continue
        for (number, start), (_, stop) in zip(pairs, pairs[1:] + [(0, len(o.data))]):
            found.setdefault(number, Object(o.data[start:stop].strip()))
    trailers = found.pop("trailers", []) + [d[m.end():m.end() + 2000] for m in re.finditer(rb"\btrailer\b", d)]
    root = None
    for t in trailers:
        if b"/Encrypt" in t:
            return {}, None
        if m := re.search(rb"/Root\s+(\d+)\s+\d+\s+R", t):
            root = int(m[1])
    return (found, root) if root in found else ({}, None)


def pack(rng, data):
    """A stream packed in some way: its filters, and its bytes."""
    names, parms = [], []
    for _ in range(rng.choice([1, 1, 1, 1, 1, 2, 3])):
        way = rng.choice(["flate"] * 5 + ["rows", "hex", "85", "runs", "plain"])
        parm = b"null"
        if way == "flate":
            data = zlib.compress(data, rng.choice([1, 6, 9]))
            if rng.random() < 0.05:
                data = data[:rng.randrange(len(data) + 1)]
            names.insert(0, b"/FlateDecode")
        elif way == "rows":
            width = rng.choice([1, 4, 5, 80])
            data = zlib.compress(b"".join(bytes([rng.randrange(6)]) + data[i:i + width] for i in range(0, min(len(data), 100_000), width)))
            names.insert(0, b"/FlateDecode")
            parm = b"<</Predictor %d/Columns %d>>" % (rng.choice([2, 10, 12, 15]), width)
        elif way == "hex":
            data = data.hex().encode() + b">"
            names.insert(0, b"/ASCIIHexDecode")
        elif way == "85":
            import base64
            data = base64.a85encode(data) + b"~>"
            names.insert(0, b"/ASCII85Decode")
        elif way == "runs":
            data = b"".join(bytes([len(data[i:i + 128]) - 1]) + data[i:i + 128] for i in range(0, len(data), 128)) + b"\x80"
            names.insert(0, b"/RunLengthDecode")
        else:
            continue
        parms.insert(0, parm)
    if not names:
        return b"", data
    if len(names) == 1 and parms[0] == b"null":
        return b"/Filter" + names[0], data
    return b"/Filter[" + b"".join(names) + b"]/DecodeParms[" + b" ".join(parms) + b"]", data


def write(objects, root, rng=None):
    """The file of these objects. With `rng`, streams are packed anew and objects may be put into a stream too."""
    out = bytearray(b"%PDF-1.7\n")
    places, inside = {}, {}
    in_streams = rng is not None and rng.random() < 0.3
    size = max(objects) + 1
    if in_streams:
        small = [n for n, o in objects.items() if o.data is None and rng.random() < 0.8]
        for i in range(0, len(small), 50):
            part = small[i:i + 50]
            body, index = b"", b""
            for k, n in enumerate(part):
                index += b"%d %d " % (n, len(body))
                body += objects[n].head + b"\n"
                inside[n] = (size, k)
            packed = zlib.compress(index + body)
            places[size] = len(out)
            out += b"%d 0 obj\n<</Type/ObjStm/N %d/First %d/Filter/FlateDecode/Length %d>>\nstream\n" % (size, len(part), len(index), len(packed))
            out += packed + b"\nendstream\nendobj\n"
            size += 1
    for n, o in objects.items():
        if n in inside:
            continue
        places[n] = len(out)
        out += b"%d 0 obj\n" % n
        if o.data is None:
            out += o.head
        else:
            filters, data = pack(rng, o.data) if rng and o.packed else (b"", o.data)
            length = len(data) if not rng or rng.random() < 0.97 else rng.choice([0, 1, len(data) - 1, len(data) + 1, 99999999])
            end = o.head.rfind(b">>")
            head = LENGTH.sub(b"", o.head[:end], count=1)
            out += head + b"/Length %d" % length + filters + b">>\nstream\n" + data + b"\nendstream"
        out += b"\nendobj\n"
    at = len(out)
    if in_streams:
        places[size] = at
        rows = b"\0" * 7
        for n in range(1, size + 1):
            if n in inside:
                rows += b"\2" + inside[n][0].to_bytes(4, "big") + inside[n][1].to_bytes(2, "big")
            else:
                rows += (b"\1" if n in places else b"\0") + places.get(n, 0).to_bytes(4, "big") + b"\0\0"
        rows = zlib.compress(rows)
        out += b"%d 0 obj\n<</Type/XRef/W[1 4 2]/Size %d/Root %d 0 R/Filter/FlateDecode/Length %d>>\nstream\n" % (size, size + 1, root, len(rows))
        out += rows + b"\nendstream\nendobj\n"
    else:
        out += b"xref\n0 1\n0000000000 65535 f \n"
        for n in sorted(places):
            out += b"%d 1\n%010d 00000 n \n" % (n, places[n])
        out += b"trailer\n<</Size %d/Root %d 0 R>>\n" % (size, root)
    return bytes(out) + b"startxref\n%d\n%%%%EOF\n" % at


def is_encrypted(path):
    d = path.read_bytes()
    return b"/Encrypt" in d


def some_range(rng, n, most=64):
    a = rng.randrange(n + 1)
    return a, min(n, a + int(most ** rng.random()))


def change_bytes(rng, d):
    d = bytearray(d)
    for _ in range(rng.choice([1, 1, 2, 5, 20])):
        if not d:
            break
        way = rng.randrange(7)
        a, b = some_range(rng, len(d))
        if way < 2:
            i = rng.randrange(len(d))
            d[i] = rng.randrange(256) if way else d[i] ^ 1 << rng.randrange(8)
        elif way == 2:
            del d[a:b]
        elif way == 3:
            d[a:a] = d[a:b] * rng.choice([1, 1, 2, 50])
        elif way == 4:
            c, e = some_range(rng, len(d), 1000)
            d[a:b] = d[c:e]
        elif way == 5:
            d[a:a] = rng.choice(NUMBERS + WORDS)
        elif rng.random() < 0.3:
            del d[a:]
    return bytes(d)


def change_number(rng, w):
    way = rng.randrange(4)
    if way == 0 or not re.fullmatch(rb"-?\d{1,15}", w):
        return rng.choice(NUMBERS)
    n = int(w)
    return b"%d" % (n + rng.choice([-1, 1]) if way == 1 else -n if way == 2 else n * rng.choice([2, 10, 1000]))


def change_words(rng, d, extra, times=None):
    """Changes some words of an object or of a page's commands."""
    words = TOKEN.findall(d)
    for _ in range(times or rng.choice([1, 1, 2, 4, 10])):
        full = [i for i, w in enumerate(words) if not w.isspace()]
        if not full:
            return b" " + rng.choice(extra)
        i = rng.choice(full)
        w = words[i]
        way = rng.randrange(8)
        if way < 3 and re.match(rb"[-+.\d]", w):
            words[i] = change_number(rng, w)
        elif way < 3 and w[:1] in b"(<" and len(w) > 2:
            words[i] = w[:1] + change_bytes(rng, w[1:-1]) + w[-1:]
        elif way == 3:
            words[i] = words[rng.choice(full)]
        elif way == 4:
            del words[i:i + rng.choice([1, 1, 2, 9])]
        elif way == 5:
            j = i + rng.choice([1, 2, 5, 20])
            words[i:i] = words[i:j] * rng.choice([1, 1, 3, 40]) + [b" "]
        else:
            words[i:i] = [b" ", rng.choice(extra), b" "]
    return b"".join(words)


def change_table(rng, d):
    """Changes the table of contents and what says where it is."""
    spots = [m.start() for m in re.finditer(rb"startxref|trailer|\bxref|/Prev|/XRefStm|/Size|/Index|/W\s*\[|/Root|/First|/N \d|/Length|\d+ \d+ obj", d)]
    if not spots:
        return change_bytes(rng, d)
    for at in sorted(rng.sample(spots, min(len(spots), rng.choice([1, 1, 2, 3]))), reverse=True):
        end = at + rng.choice([30, 60, 300])
        numbers = [m for m in re.finditer(rb"\d+", d[at:end])]
        if not numbers:
            continue
        m = rng.choice(numbers)
        # as long as before, or everything behind it moves too
        new = change_number(rng, m[0])
        if rng.random() < 0.7:
            new = new[:len(m[0])].rjust(len(m[0]), rng.choice([b"0", b" "]))
        d = d[:at + m.start()] + new + d[at + m.end():]
    if rng.random() < 0.2:
        # one more change of the file, with a table that says something odd
        n = rng.randrange(1, 30)
        at = len(d)
        prev = re.findall(rb"startxref\s+(\d+)", d)
        d += b"\nxref\n%d 1\n%010d %05d %s \ntrailer\n<</Size %d/Prev %s>>\nstartxref\n%d\n%%%%EOF\n" % (
            n, rng.choice([0, at, rng.randrange(at)]), rng.choice([0, 0, 1, 65535]), rng.choice([b"n", b"f"]), n + 1, prev[-1] if prev else b"0", at + 1)
    return d


encrypted = [] if options.check or options.hostile else [p for p in files if is_encrypted(p)]


def change(seed):
    """The file of a seed, and what is said of it."""
    rng = random.Random(seed)
    path = rng.choice(files)
    way = options.only or rng.choice(WAYS)
    if way == "encrypted" and not encrypted:
        way = "bytes"
    if way == "encrypted":
        path = rng.choice(encrypted)
        d = path.read_bytes()
        said = [m.start() for m in ENCRYPTED.finditer(d)]
        if rng.random() < 0.25 or not said:
            return path, way, rng.choice([change_bytes, change_table])(rng, d)
        for _ in range(rng.choice([1, 1, 2, 4])):
            at = min(rng.choice(said), len(d))
            end = at + rng.choice([20, 60, 150])
            d = d[:at] + change_words(rng, d[at:end], NUMBERS + SECRETS, 1) + d[end:]
        return path, way, d
    d = path.read_bytes()
    if way == "bytes":
        return path, way, change_bytes(rng, d)
    if way == "table":
        return path, way, change_table(rng, d)
    objects, root = objects_of(d)
    if not objects:
        return path, "bytes", change_bytes(rng, d)
    streams = [n for n, o in objects.items() if o.data is not None]
    maps = [n for n in streams if b"beginbf" in objects[n].data or b"begincid" in objects[n].data or re.search(rb"/Length[123]\b|/Type1C|/CIDFontType0C|/OpenType", objects[n].head)]
    pages = [n for n in streams if n not in maps and b"/Image" not in objects[n].head and objects[n].packed | (b"/Filter" not in objects[n].head)]
    fonts = [n for n, o in objects.items() if re.search(rb"/Font\b|/FontDescriptor|/CIDFont|/Encoding|/W\s*\[", o.head)]
    names = list({w for o in objects.values() for w in re.findall(rb"/[A-Za-z0-9]+", o.head[:3000])})
    names.sort()
    refs = [b"%d 0 R" % n for n in objects]
    if way == "drawing":
        for n in pages:
            # `i` does nothing, but takes the operands
            objects[n].data = SHOWS.sub(b"i", objects[n].data)
    for _ in range(rng.choice([1, 1, 2, 3]) if way != "drawing" else rng.choice([0, 1, 1, 2])):
        if way == "values":
            change_values(rng, objects, refs)
        elif way == "lookups" and pages:
            change_lookups(rng, objects, pages, refs)
            break
        elif way in ("commands", "drawing") and pages:
            o = objects[rng.choice(pages)]
            if rng.random() < 0.9:
                o.data = change_words(rng, o.data, COMMANDS * 3 + names + NUMBERS)
            else:
                o.data = change_bytes(rng, o.data)
        elif way == "fonts" and maps + fonts:
            n = rng.choice(maps + fonts if rng.random() < 0.7 and maps else fonts or maps)
            o = objects[n]
            if o.data is not None and rng.random() < 0.8:
                is_text = b"beginbf" in o.data or b"begincid" in o.data
                o.data = change_words(rng, o.data, NUMBERS + [b"<0041>", b"<00>", b"<FFFF>", b"<D83DDE00>", b"beginbfchar", b"endbfrange", b"usecmap"]) if is_text else change_bytes(rng, o.data)
            else:
                o.head = change_words(rng, o.head, NUMBERS + WORDS + names + refs)
        else:
            o = objects[rng.choice(list(objects))]
            o.head = change_words(rng, o.head, NUMBERS + WORDS + names + refs * 3)
    return path, way, write(objects, root, rng)


# the dictionaries whose values are changed, by a word they have
KINDS = [re.compile(w) for w in (
    rb"/BaseFont\b|/Subtype\s*/(?:Type[013]|TrueType|MMType1|CIDFont)", rb"/FontDescriptor\b(?!\s+\d)|/FontBBox|/StemV", rb"/Differences|/BaseEncoding|/CIDSystemInfo",
    rb"/ExtGState|/Type\s*/ExtGState|/(?:ca|CA|LW|BM|SMask)\b", rb"/Resources\b|/ProcSet|/Font\s*<<|/XObject\s*<<|/Properties", rb"/Annot\b|/Annots|/AP\b|/Widget|/Link")]
# entries that such a dictionary may lack, with a value
ENTRIES = b"""/Encoding /MacRomanEncoding|/Encoding /WinAnsiEncoding|/Encoding /StandardEncoding|/Encoding<</BaseEncoding/MacRomanEncoding>>
/Encoding<</BaseEncoding/WinAnsiEncoding/Differences[65/B 66/one/two]>>|/Encoding<</Differences[65/a.alt/uni0042/g3 120/Euro/fi]>>|/Encoding /Identity-H
/BaseFont /Symbol|/BaseFont /Helvetica|/BaseFont /ABCDEF+CMR10|/BaseFont /ZapfDingbats|/Subtype /Type1|/Subtype /TrueType|/Subtype /Type3
/FirstChar 32|/LastChar 90|/Widths[500 600 700]|/DW 500|/DW2[880 -1000]|/W[1[500 600]3 9 700]|/W2[1 9 -500 250 800]|/CIDToGIDMap /Identity|/ToUnicode /Identity-H
/FontName /Arial|/Flags 4|/Flags 32|/Flags 65568|/Flags 262176|/ItalicAngle -12|/Ascent 800|/Descent -200|/Descent 200|/CapHeight 700|/MissingWidth 300|/StemV 80|/FontWeight 700
/FontBBox[0 -200 1000 900]|/CharSet(/A/B)|/FontFile 5 0 R|/FontFile2 5 0 R|/FontFile3 5 0 R|/FontMatrix[.001 0 0 .001 0 0]
/ca .5|/CA .5|/ca 0|/LW 5|/BM /Multiply|/BM[/None/Normal]|/SMask /None|/SMask<</S/Alpha>>|/Font[5 0 R 12]|/D[[3]0]|/TR /Identity|/AIS true|/TK false|/OP true
/F 2|/F 4|/AS /Off|/AS /Yes|/Rect[0 0 100 100]|/Contents(x)|/OC 5 0 R|/MCID 1|/ActualText(x)|/Matrix[2 0 0 2 0 0]|/BBox[0 0 9 9]""".replace(b"\n", b"|").split(b"|")


def entries_of(words):
    """The entries of the dictionaries in a text, those in others too, and the items of lists: the place of the key, which is that of
    the value for an item, and those where the value starts and ends."""
    found, open_ones = [], []
    full = [i for i, w in enumerate(words) if not w.isspace()]
    k = 0
    while k < len(full):
        i = full[k]
        w = words[i]
        if w in (b"<<", b"["):
            open_ones.append([w, i, None])
            k += 1
            continue
        if w in (b">>", b"]"):
            if not open_ones:
                break
            start = open_ones.pop()[1]
            end = i + 1
        else:
            start = i
            if k + 2 < len(full) and words[full[k + 2]] == b"R" and w.isdigit():
                k += 2
            end = full[k] + 1
        k += 1
        if not open_ones:
            continue
        around = open_ones[-1]
        if around[0] == b"[":
            found.append((start, start, end))
        elif around[2] is None:
            around[2] = start
        else:
            found.append((around[2], start, end))
            around[2] = None
    return found


def other_value(rng, old, refs, objects):
    """Something else than a value in its place: often of a kind that nobody expects there."""
    way = rng.randrange(14)
    if way < 2:
        return b"null"
    if way == 2:
        return b"%d 0 R" % (max(objects) + 1000)
    if way in (3, 4):
        # the same or nothing, in an object of its own
        n = max(objects) + 1
        objects[n] = Object(old if way == 3 else b"null")
        return b"%d 0 R" % n
    if way == 5:
        return b"(" + old.lstrip(b"/").replace(b"(", b"").replace(b")", b"") + b")"
    if way == 6 and old[:1] == b"(":
        return b"/" + re.sub(rb"[^A-Za-z0-9]", b"", old)
    if way == 7:
        return b"[" + old + b"]"
    if way == 8:
        return b"<</Type/Font/Name " + old + b">>"
    if way == 9:
        return rng.choice([b"[]", b"<<>>", b"()", b"/", b"true", b"false"])
    if way == 10 and re.fullmatch(rb"-?\d+", old):
        return rng.choice([old + b".5", b"-" + old.lstrip(b"-"), old + b".0"])
    if way == 11:
        return rng.choice(refs)
    return rng.choice(NUMBERS + [b"0", b"1", b"/Name", b"/WinAnsiEncoding", b"/MacRomanEncoding", b"/A", b"/fi", b"(MacRomanEncoding)", b"/Identity-H", b"[0 0 0 0]", b"[1 2 3]"])


def change_values(rng, objects, refs):
    """Changes entries of one object to values of another kind."""
    kind = rng.choice(KINDS)
    fitting = [n for n, o in objects.items() if kind.search(o.head[:20_000])]
    if not fitting:
        fitting = list(objects)
    o = objects[rng.choice(fitting)]
    words = TOKEN.findall(o.head)
    entries = entries_of(words)
    if not entries or rng.random() < 0.2:
        end = o.head.rfind(b">>")
        if end >= 0:
            o.head = o.head[:end] + b" " + rng.choice(ENTRIES) + o.head[end:]
        return
    key, start, end = rng.choice(entries)
    old = b"".join(words[start:end])
    way = rng.random()
    if way < 0.08:
        words[key:end] = [b" "]
    elif way < 0.16:
        # the same key twice
        words[end:end] = [b" "] + words[key:start] + [b" ", other_value(rng, old, refs, objects), b" "]
    else:
        words[start:end] = [b" ", other_value(rng, old, refs, objects), b" "]
    o.head = b"".join(words)


LOOKUP = re.compile(rb"(?:/[^\s/<>()\[\]{}%]+\s*)?/[^\s/<>()\[\]{}%]+\s+(?:[-+.\d]+\s+)?(?:Tf|gs|Do|cs|CS|scn|SCN|sh|BDC|DP)(?=[\s/\[(<]|$)")
FOLDERS = re.compile(rb"/(?:Font|ExtGState|XObject|ColorSpace|Properties|Shading|Pattern)\s*<<")
# for each folder of a page's resources, commands that take something from it, and what this may be: %s stands for many entries
TAKEN = {
    b"/Font": ([b"/M 9 Tf", b"BT /M 9 Tf (a) Tj ET"], [b"<<%s/Type/Font/Subtype/Type1/BaseFont/Helvetica>>", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<<%s/Differences[65/B]>>>>"]),
    b"/ExtGState": ([b"/M gs", b"q /M gs Q"], [b"<<%s/ca .5>>", b"<<%s/LW 3>>", b"<</SMask<<%s/S/Alpha>>>>", b"<</Font[<<%s/Type/Font/Subtype/Type1/BaseFont/Helvetica>> 9]>>"]),
    b"/ColorSpace": ([b"/M cs", b"/M CS .5 SCN", b"/M cs .5 sc 0 0 5 5 re f", b"BI /W 1/H 1/BPC 8/CS/M ID x EI"], [b"[/Indexed/DeviceRGB 0<000000>%s]", b"<<%s>>", b"[/Separation/X/DeviceRGB<<%s/FunctionType 2/N 1/Domain[0 1]>>]", b"[/CalRGB<<%s/WhitePoint[1 1 1]>>]"]),
    b"/Pattern": ([b"/M scn", b"/Pattern cs /M scn", b"/Pattern cs /M scn 0 0 5 5 re f"], [b"<<%s>>", b"<<%s/PatternType 2/Shading<</ShadingType 2/ColorSpace/DeviceRGB>>>>"]),
    b"/Shading": ([b"/M sh"], [b"<<%s/ShadingType 2/ColorSpace/DeviceRGB/Function<</FunctionType 2/N 1/Domain[0 1]>>>>", b"<<%s>>"]),
    b"/Properties": ([b"/P /M BDC EMC", b"/P /M DP", b"/OC /M BDC (a) Tj EMC"], [b"<<%s>>", b"<<%s/MCID 1>>", b"<<%s/Type/OCG/ActualText(b)>>"]),
    b"/XObject": ([b"/M Do"], [b"<<%s/Subtype/Image/Width 1/Height 1>>", b"<<%s>>"])}


def change_lookups(rng, objects, pages, refs):
    """Repeats commands of a page that look up a name, and may fill the dictionaries that these are in."""
    o = objects[rng.choice(pages)]
    if rng.random() < 0.6:
        # something with a great many entries, which a page asks for by the same name
        folder = rng.choice(list(TAKEN))
        commands, made = TAKEN[folder]
        count = rng.choice([10, 3000, 60_000])
        n = max(objects) + 1
        many = b"0 " * count if b"%s]" in (what := rng.choice(made)) else b"".join(b"/k%d 0" % i for i in range(count))
        objects[n] = Object(what.replace(b"%s", many))
        for x in objects.values():
            inside = re.compile(folder + rb"\s*<<")
            if inside.search(x.head):
                x.head = inside.sub(folder + b"<</M %d 0 R" % n, x.head)
            else:
                x.head = re.sub(rb"/Resources\s*<<", b"/Resources<<" + folder + b"<</M %d 0 R>>" % n, x.head)
        o.data = (rng.choice(commands) + b" ") * rng.choice([100, 3000, 60_000]) + o.data
        return
    found = list(LOOKUP.finditer(o.data))
    made = [b"/F1 12 Tf", b"/GS0 gs", b"/None gs", b"/None 1 Tf", b"/Cs1 cs", b"/P0 scn", b"/Sh0 sh", b"/P /MC0 BDC EMC", b"/P /None BDC EMC", b"/P /MC0 DP", b"/Im0 Do"]
    m = rng.choice(found) if found else None
    at = m.start() if m else 0
    commands = [x[0] for x in rng.sample(found, min(len(found), rng.choice([1, 1, 2, 5])))] + rng.sample(made, rng.choice([0, 1, 3]))
    commands = [c + b" EMC" if c.endswith(b"BDC") else b"q " + c + b" Q" if rng.random() < 0.2 else c for c in commands or made]
    times = rng.choice([100, 3000, 30_000, 100_000]) // len(commands)
    many = (b" " + b" ".join(commands)) * times + b" "
    if rng.random() < 0.2:
        many = b" ".join(rng.choice(commands).replace(b"/", b"/X%d" % i, 1) for i in range(min(times, 30_000))) + b" "
    o.data = o.data[:at] + many + o.data[at:]
    if rng.random() < 0.5:
        holders = [x for x in objects.values() if FOLDERS.search(x.head)]
        if holders:
            x = rng.choice(holders)
            place = rng.choice(list(FOLDERS.finditer(x.head))).end()
            value = rng.choice([b"null", b"0", rng.choice(refs), b"<</A 1>>"])
            x.head = x.head[:place] + b"".join(b"/Zz%d %s" % (i, value) for i in range(rng.choice([100, 5000, 50_000]))) + x.head[place:]


def limit():
    # more than --memory, so that a file that needs more is told from one that can't have it
    most = (options.memory + 2000) << 20
    resource.setrlimit(resource.RLIMIT_AS, (most, most))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


# the time and the MB that the last run of a thread took
last = threading.local()


def run(path, *what):
    """Runs bp dump. What it wrote, and what went wrong with the program."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen([ROOT / "bp", "dump", *what, path], stdout=out, stderr=err, env=env, preexec_fn=limit)
        timer = threading.Timer(options.timeout, lambda: os.kill(p.pid, signal.SIGKILL))
        timer.start()
        _, status, used = os.wait4(p.pid, 0)
        last.seconds, last.memory = used.ru_utime + used.ru_stime, used.ru_maxrss * (1 if sys.platform == "darwin" else 1024) >> 20
        is_late = not timer.is_alive()
        timer.cancel()
        p.returncode = code = os.waitstatus_to_exitcode(status)
        out.seek(0), err.seek(0)
        said = err.read().decode(errors="replace")
        if is_late and code == -signal.SIGKILL:
            return b"", "takes too long"
        if code and "blood failure" in said:
            where = re.search(r"blood failure: ([^\n]*)", said)
            return out.read(), "stops: " + re.sub(r"\d{3,}", "N", where[1])[:250]
        if code < 0:
            return out.read(), f"stops with {signal.Signals(-code).name}: {said[-200:].strip()}"
        if code:
            return out.read(), f"ends with {code}: {said[-200:].strip()}"
        if last.memory > options.memory:
            return out.read(), "needs too much memory"
        return out.read(), None


pages = collections.Counter()
counting = threading.Lock()


def finding(path):
    """What is wrong with our reader on a file, in words that are the same for the same fault. And whether PDFium is at fault."""
    out, trouble = run(path, "--letters")
    if trouble:
        _, own = run(path, "--letters", "--alone")
        return (own, False) if own else (None, trouble)
    for line in out.splitlines():
        try:
            p = json.loads(line)
        except ValueError:
            return "a line that isn't JSON", False
        if p.get("problem"):
            return re.sub(r"\d+", "N", p["problem"]), False
        if "state" in p:
            with counting:
                pages[p["reason"] if p["state"] == "left" else p["state"]] += 1
        if p.get("state") == "differs":
            d = p["differences"]
            fields, known = {x["field"] for x in d}, set(options.known.split(","))
            if fields & known and fields <= known | {"item"}:
                continue
            what = ", ".join(sorted({x["field"] for x in d})) if d else (p["layer"] or p["reason"])
            return "differs: " + re.sub(r"-?\d[\d.e+-]*", "N", what), False
        # a box that is refused, such as a damaged one, is no difference
        if (p.get("layer") or "").split(":")[0] in ("box", "rotation") and "PDFium's" in p["layer"]:
            return "differs: " + p["layer"].split(":")[0], False
    # a page may take us longer than PDFium, but not far longer. A page that we leave costs what PDFium takes for it as well
    whole = json.loads(out.splitlines()[-1]) if out.strip() else {}
    if whole.get("all_ms", 0) > 1000 * SLOW:
        # the time that a busy machine takes from us isn't counted here
        run(path, "--letters", "--alone")
        if last.seconds > SLOW and last.seconds * 1000 > 5 * (whole["pdfium_open_ms"] + whole["pdfium_all_ms"]):
            return "far slower than PDFium", False
    if options.facts:
        out, trouble = run(path, "--page-facts")
        if trouble:
            _, own = run(path, "--letters", "--alone")
            return (own, False) if own else (None, "page facts: " + trouble)
        for line in out.decode(errors="replace").splitlines():
            if line.startswith("differs"):
                return "page facts differ: " + line.split("\t")[1], False
    return None, False


def smaller(path, what):
    """Makes a file with a finding as small as it goes, by leaving out objects, then words. The path, or None if that hides it."""
    objects, root = objects_of(path.read_bytes())
    small = path.with_name(path.stem + "-small.pdf")
    until = time.time() + 120
    def shows(objects):
        if root not in objects or time.time() > until:
            return False
        trial = small.with_suffix(".trial")
        trial.write_bytes(write(objects, root))
        is_same = finding(trial)[0] == what
        if is_same:
            trial.replace(small)
        else:
            trial.unlink()
        return is_same
    if not objects or not shows(objects):
        return None
    for n in sorted(objects, reverse=True):
        rest = {k: o for k, o in objects.items() if k != n}
        if shows(rest):
            objects = rest
    for part in ("data", "head"):
        for n in list(objects):
            o = objects[n]
            if getattr(o, part) is None:
                continue
            words = TOKEN.findall(getattr(o, part))
            step = max(1, len(words) // 2)
            while True:
                i = 0
                while i < len(words):
                    fewer = words[:i] + words[i + step:]
                    new = Object(o.head, o.data, o.packed)
                    setattr(new, part, b"".join(fewer))
                    if shows({**objects, n: new}):
                        words = fewer
                        objects[n] = o = new
                    else:
                        i += step
                if step == 1 or time.time() > until:
                    break
                step //= 2
    return small


def page_file(commands=b"", resources=b"", page=b"", more={}, kids=b"[3 0 R]", count=1, pages=b"", packed=False):
    """A file with one page, object 3, whose commands are object 4. `more` has other objects from number 5 on."""
    objects = {
        1: Object(b"<</Type/Catalog/Pages 2 0 R>>"),
        2: Object(b"<</Type/Pages/Kids" + kids + b"/Count %d%s>>" % (count, pages)),
        3: Object(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<<" + resources + b">>" + page + b">>"),
        4: Object(b"<</Filter/FlateDecode>>", zlib.compress(commands)) if packed else Object(b"<<>>", commands),
        **more}
    return write(objects, 1)


def form(commands, resources=b"", more=b"", box=b"[0 0 100 100]"):
    return Object(b"<</Type/XObject/Subtype/Form/BBox" + box + b"/Resources<<" + resources + b">>" + more + b">>", commands)


def bomb(size, times):
    """Zeros packed `times` times over, and the filters."""
    packer = zlib.compressobj(9)
    d = b"".join(packer.compress(b" " * (1 << 20)) for _ in range(size >> 20)) + packer.flush()
    for _ in range(times - 1):
        d = zlib.compress(d, 9)
    return Object(b"<</Filter[" + b"/FlateDecode" * times + b"]>>", d)


def packed_table(rows, more, widths=b"[1 4 2]", number=9):
    d = zlib.compress(rows)
    return b"%d 0 obj\n<</Type/XRef/W%s/Root 1 0 R/Filter/FlateDecode/Length %d%s>>\nstream\n" % (number, widths, len(d), more) + d + b"\nendstream\nendobj\n"


def secret(d, key):
    """Bytes as Type 1 fonts hide them."""
    out = bytearray()
    for b in d:
        out.append(b ^ key >> 8)
        key = ((out[-1] + key) * 52845 + 22719) & 0xFFFF
    return bytes(out)


def type1_font(head, private=b""):
    glyph = secret(b"\0\0\0\0\x8b\x8b\x0d\x0e", 4330)
    private = b"\0\0\0\0/Private 5 dict dup begin\n" + private + b"/CharStrings 2 dict dup begin\n" + b"".join(b"/%s %d RD %s ND\n" % (n, len(glyph), glyph) for n in (b".notdef", b"A")) + b"end end\n"
    return b"%!PS-AdobeFont-1.0: A\n/FontMatrix [0.001 0 0 0.001 0 0] def\n/FontBBox {0 0 9 9} def\n" + head + b"currentfile eexec\n" + secret(private, 55665)


def long_cff_font(glyphs):
    """Each glyph draws the same 54,000 lines."""
    index = lambda pieces: struct.pack(">HB", len(pieces), 4) + b"".join(struct.pack(">I", 1 + sum(map(len, pieces[:i]))) for i in range(len(pieces) + 1)) + b"".join(pieces) if pieces else b"\0\0"
    lines = index([b"\x8c\x8c\x05" * 6000 + b"\x0b", b"\x20\x1d" * 9 + b"\x0b"])
    top = lambda at: b"\x1d" + struct.pack(">i", at + 5) + b"\x0f\x1d" + struct.pack(">i", at) + b"\x11"
    start = b"\1\0\4\2" + index([b"A"])
    at = len(start + index([top(0)]) + index([]) + lines)
    # the names of the glyphs behind the glyphs
    drawn = index([b"\x0e"] + [b"\x8c\x8c\x15\x21\x1d\x0e"] * glyphs)
    names = b"\x1d" + struct.pack(">i", at + len(drawn)) + b"\x0f\x1d" + struct.pack(">i", at) + b"\x11"
    return start + index([names]) + index([]) + lines + drawn + b"\2" + struct.pack(">HH", 1, glyphs - 1)


def font_file(key, font, more=b"", fonts=1):
    codes = bytes(range(33, 127)).hex().encode()
    return page_file(b"BT " + b"".join(b"/F%d 1 Tf <%s> Tj " % (n, codes) for n in range(fonts)) + b"ET", b"/Font<<" + b"".join(b"/F%d %d 0 R" % (n, n + 7) for n in range(fonts)) + b">>", more={
        5: Object(b"<</Type/FontDescriptor/FontName/A/Flags 4/FontBBox[0 0 9 9]/" + key + b" 6 0 R>>"), 6: Object(b"<<" + more + b">>", font),
        **{n + 7: Object(b"<</Type/Font/Subtype/Type1/BaseFont/A/FontDescriptor 5 0 R>>") for n in range(fonts)}})


def hostile_files():
    """Files made to need too much time or memory, or to overflow something, each with what it does."""
    X = b"/XObject<<%s>>"
    yield "300 MB of commands from 300 KB", page_file(more={4: bomb(300 << 20, 1)})
    yield "300 MB of commands from 1 KB", page_file(more={4: bomb(300 << 20, 2)})
    yield "200 MB of commands", page_file(more={4: bomb(200 << 20, 2)})
    yield "the same 200 MB as contents 1,000 times", page_file(more={3: Object(b"<</Type/Page/Parent 2 0 R/Contents[" + b"4 0 R " * 1000 + b"]>>"), 4: bomb(200 << 20, 2)})
    yield "1,000 pages of the same 200 MB", page_file(kids=b"[" + b"".join(b"%d 0 R " % n for n in range(10, 1010)) + b"]", count=1000, more={
        **{n: Object(b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>") for n in range(10, 1010)}, 4: bomb(200 << 20, 2)})
    yield "200 MB of run lengths", page_file(more={4: Object(b"<</Filter[/FlateDecode/RunLengthDecode]>>", zlib.compress(b"\x81 " * (200 << 13)))})
    yield "a long LZW stream", page_file(more={4: Object(b"<</Filter[/FlateDecode/LZWDecode]>>", zlib.compress(b"\x80\x0b\x60\x50" * 10_000_000))})
    yield "10 million operands", page_file(b"1 " * 10_000_000, packed=True)
    yield "10 million operands in a list", page_file(b"[" + b"1 " * 10_000_000 + b"] TJ", packed=True)
    yield "10 million names", page_file(b"/A " * 10_000_000, packed=True)
    yield "2 million fonts that aren't there", page_file(b"".join(b"/F%d 1 Tf " % n for n in range(2_000_000)), packed=True)
    yield "q 5 million times", page_file(b"q " * 5_000_000, packed=True)
    yield "marked contents 3 million deep", page_file(b"/P BMC " * 3_000_000, packed=True)
    yield "marked contents with 3 million dictionaries", page_file(b"/P <</MCID 1/A[1 2 3]>> BDC EMC " * 3_000_000, packed=True)
    yield "5 million clips", page_file(b"0 0 5 5 re W n " * 5_000_000, packed=True)
    yield "shadings in 50,000 clips", page_file(b"0 0 5 5 re 1 1 m 2 9 l W n " * 50_000 + b"/S sh " * 50_000, b"/Shading<</S<</ShadingType 2/ColorSpace/DeviceRGB/Function 9 0 R>>>>", more={9: Object(b"<</FunctionType 2/N 1/Domain[0 1]>>")}, packed=True)
    yield "a path of 5 million points", page_file(b"0 0 m " + b"1 1 l " * 5_000_000 + b"S", packed=True)
    yield "3 million paths", page_file(b"0 0 5 5 re f " * 3_000_000, packed=True)
    yield "2 million pictures in the commands", page_file(b"BI /W 1 /H 1 /BPC 8 /CS /G ID x EI " * 2_000_000, packed=True)
    yield "pictures in the commands without an end", page_file(b"BI /W 9 /H 9 /BPC 8 /CS /G /F /Fl ID x " * 300_000, packed=True)
    yield "a picture in the commands of a size that overflows", page_file(b"BI /W 2147483647 /H 2147483647 /BPC 32 /CS /CMYK ID x EI q Q")
    yield "lists 100,000 deep", page_file(b"[" * 100_000 + b"]" * 100_000 + b" TJ")
    yield "dictionaries 100,000 deep", page_file(b"/P " + b"<</A" * 100_000 + b" BDC")
    yield "a text with 100,000 brackets", page_file(b"(" * 100_000 + b")" * 100_000 + b" Tj")
    yield "texts of 100 MB", page_file(b"(" + b"a" * 100_000_000 + b") Tj", packed=True)
    yield "a comment of 100 MB", page_file(b"%" + b"a" * 100_000_000, packed=True)
    # forms
    yield "a form that draws itself", page_file(b"/A Do", X % b"/A 5 0 R", more={5: form(b"/A Do", X % b"/A 5 0 R")})
    yield "two forms that draw each other", page_file(b"/A Do", X % b"/A 5 0 R", more={5: form(b"/A Do", X % b"/A 6 0 R"), 6: form(b"/A Do", X % b"/A 5 0 R")})
    ten = {n: form(b"/A Do " * 10, X % b"/A %d 0 R" % (n + 1)) for n in range(5, 15)}
    yield "ten forms that draw the next ten times", page_file(b"/A Do", X % b"/A 5 0 R", more={**ten, 15: form(b"0 0 m 5 5 l S")})
    yield "ten forms that draw nothing ten times", page_file(b"/A Do", X % b"/A 5 0 R", more={**ten, 15: form(b"")})
    yield "1,000 forms in each other", page_file(b"/A Do", X % b"/A 5 0 R", more={**{n: form(b"/A Do", X % b"/A %d 0 R" % (n + 1)) for n in range(5, 1005)}, 1005: form(b"0 0 5 5 re f")})
    yield "a form drawn 3 million times", page_file(b"/A Do " * 3_000_000, X % b"/A 5 0 R", more={5: form(b"0 0 5 5 re f")}, packed=True)
    yield "an empty form drawn 3 million times", page_file(b"/A Do " * 3_000_000, X % b"/A 5 0 R", more={5: form(b"")}, packed=True)
    yield "30,000 forms", page_file(b"".join(b"/A%d Do " % n for n in range(5, 30_005)), X % b"".join(b"/A%d %d 0 R" % (n, n) for n in range(5, 30_005)), more={n: form(b"0 0 5 5 re f") for n in range(5, 30_005)})
    yield "forms of 100 MB that the page draws 100 times", page_file(b"/A Do " * 100, X % b"/A 5 0 R", more={5: Object(b"<</Subtype/Form/Filter/FlateDecode>>", zlib.compress(b" " * 100_000_000))})
    # numbers
    for m in (b"1e30 0 0 1e30 0 0", b"9" * 38 + b" 0 0 " + b"9" * 38 + b" 0 0", b"0 " * 6, b"-" + b"9" * 38 + b" 5 5 " + b"9" * 38 + b" 9 " + b"9" * 38, b"." + b"0" * 40 + b"1 0 0 1 0 0"):
        yield f"the matrix {m[:20].decode()}... twice", page_file(m + b" cm " + m + b" cm 0 0 m 5 5 l 1 2 3 4 5 6 c S 0 0 5 5 re W n /S sh /A Do 0 0 5 5 re f", X % b"/A 5 0 R" + b"/Shading<</S<</ShadingType 2/ColorSpace/DeviceRGB/Function 9 0 R>>>>",
            more={5: form(b"0 0 5 5 re f 0 0 m 9 9 l S", more=b"/Matrix[" + m + b"]", box=b"[" + b"9" * 38 + b" -5 -" + b"9" * 38 + b" 5]"), 9: Object(b"<</FunctionType 2/N 1/Domain[0 1]>>")})
    for n in (b"9" * 38, b"-" + b"9" * 38, b"2147483648", b"-2147483648", b"99999999999999999999", b"." + b"0" * 60 + b"1"):
        name = n[:12].decode()
        yield f"operands of {name}", page_file(b" ".join(n + b" " + c for c in b"w|J|j|M|i|Tc|Tw|Tz|TL|Ts|Tr|g|G|scn|sc|ri".split(b"|")) + b" " + b" ".join((n + b" ") * k + c for k, c in ((2, b"m"), (2, b"l"), (6, b"c"), (4, b"v"), (4, b"y"), (4, b"re"), (0, b"B"), (6, b"cm"), (6, b"Tm"), (2, b"Td"), (2, b"TD"), (0, b"T*"), (3, b"rg"), (4, b"k"), (4, b"re"), (0, b"b*"))))
        yield f"boxes of {name}", page_file(b"0 0 5 5 re f", page=b"/MediaBox[0 0 %s %s]/CropBox[-%s 0 %s 5]/Rotate %s/UserUnit %s" % (n, n, n.lstrip(b"-"), n, n, n))
        yield f"a table with the number {name}", page_file()[:-6].replace(b"/Size 5", b"/Size " + n + b"/Prev " + n)
        yield f"a predictor with {name} columns", page_file(more={4: Object(b"<</Filter/FlateDecode/DecodeParms<</Predictor 12/Columns %s/Colors %s/BitsPerComponent %s>>>>" % (n, n, n), zlib.compress(b"\2q Q"))})
    # the table of contents
    plain = page_file(b"q Q")
    at = len(plain)
    yield "a table that leads to itself", plain + b"xref\n0 0\ntrailer\n<</Size 5/Root 1 0 R/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (at, at)
    chain, before = bytearray(plain), int(re.search(rb"startxref\n(\d+)", plain)[1])
    for _ in range(50_000):
        here = len(chain)
        chain += b"xref\n0 0\ntrailer\n<</Size 5/Root 1 0 R/Prev %d>>\n" % before
        before = here
    yield "50,000 tables, each before the next", bytes(chain) + b"startxref\n%d\n%%%%EOF\n" % before
    for rows, more in ((b"\0" * 7, b"/Size 2147483647"), (b"\0" * 7, b"/Size 4194304/Index[0 2147483647]"), (b"", b"/Size 9/Index[" + b"4194303 0 " * 100_000 + b"]"),
                       (b"\1\0\0\0\1\0\0" * 100_000, b"/Size 9/Index[" + b"4194303 1 " * 100_000 + b"]"), (b"\1" + b"\xff" * 6, b"/Size 9/Index[1 1]"), (b"\2" + b"\xff" * 6, b"/Size 9/Index[1 1]")):
        yield f"a packed table with {more[:40].decode()}", plain + packed_table(rows, more) + b"startxref\n%d\n%%%%EOF\n" % at
    yield "a packed table with widths that overflow", plain + packed_table(b"\1" * 100, b"/Size 9", b"[9999999999999 9999999999999 9999999999999]") + b"startxref\n%d\n%%%%EOF\n" % at
    yield "a packed table of 200 MB of rows", plain + packed_table(b"\0" * (200 << 20), b"/Size 4194303") + b"startxref\n%d\n%%%%EOF\n" % at
    # pages
    yield "a group of pages in itself", page_file(kids=b"[2 0 R 3 0 R]", count=2, pages=b"/Parent 2 0 R")
    yield "two groups of pages in each other", page_file(kids=b"[5 0 R]", more={5: Object(b"<</Type/Pages/Parent 2 0 R/Kids[2 0 R]/Count 1>>")})
    yield "30 groups of pages that double each time", page_file(kids=b"[5 0 R 5 0 R]", count=1 << 30, more={
        **{n: Object(b"<</Type/Pages/Parent %d 0 R/Count %d/Kids[%d 0 R %d 0 R]>>" % (n - 1, 1 << (34 - n), n + 1, n + 1)) for n in range(5, 35)}, 35: Object(b"<</Type/Page/Parent 34 0 R>>")})
    yield "a count of 2147483647 pages", page_file(count=2147483647)
    yield "a count of -1 pages", page_file(count=-1)
    many = 100_000
    yield "100,000 pages", page_file(kids=b"[" + b"".join(b"%d 0 R " % n for n in range(5, 5 + many)) + b"]", count=many, more={n: Object(b"<</Type/Page/Parent 2 0 R>>") for n in range(5, 5 + many)}) if options.timeout > 60 else page_file()
    # fonts
    yield "an encoding with the number 8#8", font_file(b"FontFile", type1_font(b"/Encoding 256 array dup 8#8 /A put def\n"))
    yield "a font with 100,000 lists of subroutines", font_file(b"FontFile", type1_font(b"/Encoding StandardEncoding def\n", b"/Subrs 9 array\ndup 0 5 RD %s NP\n" % secret(b"\0\0\0\0\x0b", 4330) + b"/Subrs 200000 array\n" * 100_000))
    yield "110 fonts whose glyphs have 54,000 lines each", font_file(b"FontFile3", long_cff_font(228), b"/Subtype/Type1C", 110)
    # objects
    yield "a stream that is its own length", page_file(more={4: Object(b"<</Length 4 0 R>>"), 3: Object(b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/MediaBox 3 0 R/Resources 3 0 R/Rotate 4 0 R>>")})
    lengths = b"".join(b"%d 0 obj\n<</Length %d 0 R>>\nstream\nq\nendstream\nendobj\n" % (n, n + 1) for n in range(4, 5000))
    places = [(int(m[1]), m.start() + at) for m in OBJECT.finditer(lengths)]
    table = b"xref\n" + b"".join(b"%d 1\n%010d 00000 n \n" % p for p in places)
    yield "5,000 streams whose length is the next", plain + lengths + table + b"trailer\n<</Size 5000/Root 1 0 R/Prev %s>>\nstartxref\n%d\n%%%%EOF\n" % (re.search(rb"startxref\n(\d+)", plain)[1], at + len(lengths))
    yield "a list of 5 million items in an object", page_file(resources=b"/A[" + b"0 " * 5_000_000 + b"]")
    yield "one list of 20,000 items that 20,000 objects are read for", page_file(b"".join(b"/A%d gs " % n for n in range(20_000)), b"/ExtGState<<" + b"".join(b"/A%d 9 0 R" % n for n in range(20_000)) + b">>", more={9: Object(b"<<" + b"".join(b"/B%d 0" % n for n in range(20_000)) + b">>")})
    # contents of 1 KB each that a page names 100,000 times
    yield "contents named 1 million times", page_file(more={3: Object(b"<</Type/Page/Parent 2 0 R/Contents[" + b"4 0 R " * 1_000_000 + b"]>>"), 4: Object(b"<<>>", b"q Q " * 256)})
    yield "a file without an end of stream, 1,000 times", re.sub(rb"/Length \d+", b"/Length 99", page_file(more={n: Object(b"<<>>", b"e" * 5000) for n in range(5, 2000)})).replace(b"endstream", b"endstrexm")


def try_hostile(made):
    name, data = made
    path = keep / (re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-") + ".pdf")
    path.write_bytes(data)
    said, own = run(path, "--letters", "--alone")
    note = f"{last.seconds:6.2f} s {last.memory:6,} MB, {len(data):>11,} bytes: {name}: {said.decode().strip()}"
    found = (own, False) if own else finding(path)
    if options.times:
        print(note + (f" (PDFium {found[1].split(chr(10))[0]})" if found[1] else ""), flush=True)
    if not found[0]:
        path.unlink()
    return None, name, "made by hand", found, path


def try_seed(seed):
    if options.check:
        path = files[seed]
        return seed, path, "as it is", finding(path), path
    path, way, data = change(seed)
    changed = keep / f"seed-{seed}.pdf"
    changed.write_bytes(data)
    found = finding(changed)
    if not found[0]:
        changed.unlink()
    return seed, path, way, found, changed


if options.make is not None:
    path, way, data = change(options.make)
    (keep / f"seed-{options.make}.pdf").write_bytes(data)
    sys.exit(f"{keep}/seed-{options.make}.pdf: {way} of {path}")

found = {}
times = collections.Counter()
pdfium = collections.Counter()
started = time.time()
if options.hostile:
    seeds = hostile_files()
elif options.check:
    seeds = iter(range(len(files)))
elif options.minutes:
    seeds = iter(range(options.seed, options.seed + 1_000_000_000))
else:
    seeds = iter(range(options.seed, options.seed + options.count))
done = 0
with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
    waiting = set()
    while True:
        while len(waiting) < (1 if options.hostile else 2) * options.jobs and not (options.minutes and time.time() - started > 60 * options.minutes):
            seed = next(seeds, None)
            if seed is None:
                break
            waiting.add(pool.submit(try_hostile if options.hostile else try_seed, seed))
        if not waiting:
            break
        ready, waiting = concurrent.futures.wait(waiting, return_when=concurrent.futures.FIRST_COMPLETED)
        for r in ready:
            seed, path, way, (what, by_pdfium), changed = r.result()
            done += 1
            if by_pdfium:
                pdfium[by_pdfium.removeprefix("page facts: ").split(":")[0]] += 1
            if not what:
                continue
            times[what] += 1
            if times[what] <= 3:
                print(f"FOUND {'' if seed is None else f'seed {seed} '}({way} of {path}): {what}\n      {changed}", flush=True)
                found.setdefault(what, changed)
            elif not options.check and not options.hostile:
                changed.unlink()
for what, path in found.items():
    if not options.check and not options.hostile:
        small = smaller(path, what)
        print(f"{times[what]:,} times: {what}\n      smallest: {small or path} ({(small or path).stat().st_size:,} bytes)")
print(f"{done:,} files in {time.time() - started:,.0f} seconds, {len(found)} kinds of findings, {sum(times.values()):,} files with one")
if not options.check and not options.hostile:
    print(f"the next seed is {options.seed + done}")
print("pages: " + ", ".join(f"{state} {n:,}" for state, n in pages.most_common()))
if pdfium:
    print("PDFium: " + ", ".join(f"{what} {n:,}" for what, n in pdfium.most_common()))
sys.exit(bool(found))
