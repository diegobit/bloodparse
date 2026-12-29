#!/usr/bin/env python3
"""Compare the tables with drawn lines that ./bp finds with those LiteParse finds, before the
Markdown stage picks among them.

Usage: scripts/compare_ruled_tables.py [-v] [DUMPS [PDF...]]

DUMPS holds one NAME.json per PDF from LiteParse itself (see scripts/dump_ruled_tables.rs), or
NAME.json.gz, and defaults to fixtures/ruled_tables. PDFs default to those in fixtures/pdf and
fixtures/ruled_tables. -v shows the first differences of each document.

Where the output differs on purpose (DIFFERENCES.md), fixtures/fixed/ruled_tables has the file that ./bp must match instead.
To save those from ./bp, by the name of the PDF: compare_ruled_tables.py --save-fixed NAME...
"""
import concurrent.futures, gzip, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
save_fixed = args[1:] if args[:1] == ["--save-fixed"] else []
if save_fixed: args = []
FIXED = ROOT / "fixtures/fixed/ruled_tables"
verbose = "-v" in args
paths = [pathlib.Path(a) for a in args if not a.startswith("-")]
dumps = paths[0] if paths else ROOT / "fixtures/ruled_tables"
pdfs = paths[1:] or sorted([*(ROOT / "fixtures/pdf").glob("*.pdf"), *(ROOT / "fixtures/ruled_tables").glob("*.pdf")])
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}


def read(name):
    plain = dumps / f"{name}.json"
    return plain.read_text() if plain.exists() else gzip.open(f"{plain}.gz", "rt").read()


def diffs(want, got, path=""):
    """Paths of the differences, with numbers as close as 32-bit floats printed by two languages
    are. None and a missing field are the same."""
    numbers = [isinstance(v, (int, float)) and not isinstance(v, bool) for v in (want, got)]
    if all(numbers):
        if abs(want - got) > 2e-6 * max(1, abs(want), abs(got)):
            yield path, want, got
    elif isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got):
            yield path + ".length", len(want), len(got)
        for i, (a, b) in enumerate(zip(want, got)):
            yield from diffs(a, b, f"{path}[{i}]")
    elif isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(want.keys() | got.keys()):
            yield from diffs(want.get(k), got.get(k), f"{path}.{k}" if path else k)
    elif want != got or type(want) is not type(got):
        yield path, want, got


def check(pdf):
    ours = FIXED / f"{pdf.stem}.json.gz"
    run = subprocess.run([ROOT / "bp", "dump", pdf, "--ruled-tables"], capture_output=True, text=True, env=env)
    got = [json.loads(l) for l in run.stdout.split("\n") if l]
    if pdf.stem in save_fixed:
        ours.parent.mkdir(parents=True, exist_ok=True)
        ours.write_bytes(gzip.compress(run.stdout.encode(), 9, mtime=0))
    text = gzip.decompress(ours.read_bytes()).decode() if not paths and ours.exists() else read(pdf.stem)
    want = [json.loads(l) for l in text.split("\n") if l]
    notes = []
    if run.returncode or len(want) != len(got):
        notes.append(f"exit {run.returncode}, {len(got)} of {len(want)} pages {run.stderr[-200:]}")
    for w, g in zip(want, got):
        notes += [f"page {w['page_number']}: {p} {str(b)[:90]!r} not {str(a)[:90]!r}" for p, a, b in diffs(w, g)]
    return pdf.stem, sum(len(p["whole"]) for p in want), notes


bad = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for name, tables, notes in pool.map(check, pdfs):
        bad += bool(notes)
        print(f"{'DIFF' if notes else 'ok  '} {name}: {tables} tables, {len(notes)} differences")
        if verbose:
            for n in notes[:12]:
                print("       " + n)
sys.exit(bool(bad))
