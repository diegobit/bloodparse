#!/usr/bin/env python3
"""Compare the pictures ./bp makes of pages with those LiteParse made (fixtures/screenshots).

NAME.json holds, for a PDF of fixtures/pdf, fixtures/extras or fixtures/screenshots, the SHA-256 of
each file `screenshot NAME.pdf` wrote, and what scripts/dump_screenshots.rs says: the screenshots of a
parse with form fields and solid rectangles, and each page's pixels for OCR at 300 dpi, with the specks
taken off scans. To save them again from a LiteParse build: compare_screenshots.py --save LITEPARSE
DUMP_SCREENSHOTS. To compare other PDFs with a LiteParse build: compare_screenshots.py --with LITEPARSE
DUMP_SCREENSHOTS PDF..."""
import concurrent.futures, hashlib, json, os, pathlib, struct, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/screenshots"
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
OURS = (ROOT / "bp", [ROOT / "bp", "dump", "--screenshots"])


def digest(data): return hashlib.sha256(data).hexdigest()


def facts_of(line):
    """A line of the dump. Numbers are compared as the 32-bit ones they are; rectangles, of which a page
    can have thousands, by their number and digest."""
    d = json.loads(line)
    if "dpi" in d:
        d["dpi"] = struct.unpack("f", struct.pack("f", d["dpi"]))[0]
    if "rects" in d:
        all = b"".join(struct.pack("4f?9s", r["x"], r["y"], r["width"], r["height"], r["is_line"], r["color"].encode()) for r in d["rects"])
        d["rects"] = f"{len(d['rects'])} {digest(all)}"
    return d


def outputs(program, dump, pdf):
    with tempfile.TemporaryDirectory() as where:
        run = subprocess.run([program, "screenshot", pdf, "--quiet", "-o", where], capture_output=True, env=env)
        files = {f.name: digest(f.read_bytes()) for f in sorted(pathlib.Path(where).iterdir())}
    lines = subprocess.run([*dump, pdf], capture_output=True, env=env)
    return {"exit": [run.returncode, bool(lines.returncode)], "files": files, "dump": [facts_of(l) for l in lines.stdout.splitlines()]}


def theirs(args): return (os.path.abspath(args[0]), [os.path.abspath(args[1])])


mode, args = (sys.argv[1], sys.argv[2:]) if sys.argv[1:2] in (["--save"], ["--with"]) else ("", [])
if mode == "--with":
    pdfs = [pathlib.Path(a) for a in args[2:]]
else:
    pdfs = sorted(p for d in ("pdf", "extras", "screenshots") for p in (ROOT / "fixtures" / d).glob("*.pdf"))


def check(pdf):
    if mode == "--save":
        (DIR / f"{pdf.stem}.json").write_text(json.dumps(outputs(*theirs(args), pdf), indent=1) + "\n")
        return "saved", ""
    want = outputs(*theirs(args), pdf) if mode == "--with" else json.loads((DIR / f"{pdf.stem}.json").read_text())
    got = outputs(*OURS, pdf)
    if got == want: return "ok", f"{len(want['files'])} pages"
    parts = [k for k in want if got[k] != want[k]]
    first = next(((w, g) for w, g in zip(want["dump"], got["dump"]) if w != g), None)
    return "FAIL", f"{', '.join(parts)} differ" + (f"\n  want {first[0]}\n  got  {first[1]}" if first else f" want {want['exit']} got {got['exit']}")


bad = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for pdf, (result, note) in zip(pdfs, pool.map(check, pdfs)):
        bad += result == "FAIL"
        if mode != "--with" or result == "FAIL": print(f"{result:4} {pdf.stem}: {note}")
if mode == "--with": print(f"{len(pdfs) - bad} of {len(pdfs)} the same")
sys.exit(bool(bad))
