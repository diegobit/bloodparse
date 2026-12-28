#!/usr/bin/env python3
"""Compare the PDFs ./bp makes of picture files with those LiteParse made (fixtures/pictures).

pictures.json there holds, for each picture file, the digests of the PDF's objects or the error's text, and the
digest of LiteParse's JSON for it, without OCR. The pixels themselves are compared, not how they are compressed: LiteParse
packs them, and bp stores them as they are. To save it again from a LiteParse build and scripts/dump_picture_pdf.rs:
compare_pictures.py --save LITEPARSE DUMP_PICTURE_PDF. To compare other pictures with a LiteParse build:
compare_pictures.py --with LITEPARSE DUMP_PICTURE_PDF PICTURE..."""
import concurrent.futures, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/pictures"
# JPEG data in a TIFF file is decoded by another library than LiteParse's, which rounds some samples up or
# down by 1 in these
GAPS = {"tiff_jpeg.tif", "tiff_jpeg_as_rgb.tif", "tiff_jpeg_grey.tif", "tiff_jpeg_grey_whole.tif"}
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}


def digest(data): return hashlib.sha256(data).hexdigest()[:32]


def objects(pdf):
    """What the PDF's objects are, found by its table of them. Pixels are told by their digest, unpacked unless they
    were taken from a PNG file as they are."""
    at = int(re.search(rb"startxref\n(\d+)\n%%EOF", pdf)[1])
    head = re.match(rb"xref\n0 (\d+)\n0000000000 65535 f \n", pdf[at:])
    start = at + head.end()
    out = []
    for i in range(1, int(head[1])):
        place = int(pdf[start + 20 * (i - 1):][:10])
        found = re.match(rb"%d 0 obj\s*(.*?)\s*(stream\r?\n|endobj)" % i, pdf[place:], re.S)
        text = found[1]
        if found[2] != b"endobj":
            begin = place + found.end()
            data = pdf[begin:begin + int(re.search(rb"/Length (\d+)", text)[1])]
            assert pdf[begin + len(data):].lstrip(b"\r\n").startswith(b"endstream")
            text = re.sub(rb"/Length \d+", b"", text)
            if b"FlateDecode" in text and b"/Predictor" not in text: data = zlib.decompress(data)
            text += b" " + (data if len(data) < 200 and b"Image" not in text else digest(data).encode())
        out.append(re.sub(r"\s+", " ", text.decode("latin-1")).strip())
    out.append(re.sub(r"\s+", " ", pdf[start + 20 * (int(head[1]) - 1):pdf.rindex(b"startxref")].decode("latin-1")).strip())
    return out


def same_error(text):
    """The kinds of errors that bp tells apart. The words are its own, as those of LiteParse come from its libraries."""
    text = text.removeprefix("image error: ").removeprefix("conversion error: ")
    if "could not be determined" in text or "UTF-8" in text or "GZip" in text or "invalid size" in text: return text
    return "error"


def parsed(program, picture):
    run = subprocess.run([program, "parse", picture, "--no-ocr", "--format", "json", "--quiet"], capture_output=True, env=env)
    return [run.returncode, digest(run.stdout)]


def theirs(program, dump, picture):
    with tempfile.TemporaryDirectory() as where:
        run = subprocess.run([dump, where, picture], capture_output=True, env=env)
        files = list(pathlib.Path(where).iterdir())
        if not files: return {"pdf": f"crash {run.returncode}", "parse": []}
        pdf = files[0].read_bytes()
        pdf = objects(pdf) if files[0].name.endswith(".pdf") else same_error(pdf.decode())
    return {"pdf": pdf, "parse": parsed(program, picture)}


def ours(picture):
    run = subprocess.run([ROOT / "bp", "dump", "--picture-pdf", picture], capture_output=True, env=env)
    if run.returncode < 0 or run.returncode > 2: return {"pdf": f"crash {run.returncode} {run.stderr[-300:]}", "parse": []}
    pdf = same_error(run.stderr.decode().strip().split("error: ", 1)[-1]) if run.returncode else objects(run.stdout)
    return {"pdf": pdf, "parse": parsed(ROOT / "bp", picture)}


mode, args = (sys.argv[1], sys.argv[2:]) if sys.argv[1:2] in (["--save"], ["--with"]) else ("", [])
saved = DIR / "pictures.json"
if mode == "--with": pictures = [pathlib.Path(a) for a in args[2:]]
else: pictures = sorted(p for p in DIR.iterdir() if p != saved)
want = {} if mode else json.loads(saved.read_text())
if mode: args = [os.path.abspath(a) for a in args[:2]]


def check(picture):
    if mode == "--save": return theirs(*args, picture), None
    return theirs(*args, picture) if mode else want[picture.name], ours(picture)


bad = gaps = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for picture, (w, g) in zip(pictures, pool.map(check, pictures)):
        if mode == "--save":
            want[picture.name] = w
            continue
        if w == g:
            if not mode: print(f"ok   {picture.name}: {'refused' if isinstance(w['pdf'], str) else 'the same PDF'}")
            continue
        if not mode and picture.name in GAPS and [p[:-32] for p in w["pdf"]] == [p[:-32] for p in g["pdf"]] and w["parse"] == g["parse"]:
            gaps += 1
            print(f"gap  {picture.name}: samples of its pixels differ by 1")
            continue
        bad += 1
        print(f"FAIL {picture.name}")
        if w["pdf"] == g["pdf"]: print(f"  only the parse: want {w['parse']} got {g['parse']}")
        elif isinstance(w["pdf"], str) or isinstance(g["pdf"], str): print(f"  want {str(w['pdf'])[:200]}\n  got  {str(g['pdf'])[:200]}")
        else:
            for a, b in zip(w["pdf"], g["pdf"]):
                if a != b: print(f"  want {a[:300]}\n  got  {b[:300]}")
if mode == "--save": saved.write_text(json.dumps(want, indent=1) + "\n")
else: print(f"{len(pictures) - bad - gaps} of {len(pictures)} the same")
sys.exit(bool(bad))
