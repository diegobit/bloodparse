#!/usr/bin/env python3
"""Compare the tables without drawn lines that ./bp finds on each page with those that LiteParse
finds, and what each way to find one makes of the text from each line on.

Usage: scripts/compare_text_tables.py [-v] [DUMPS [PDF...]]

DUMPS holds one NAME.json per PDF from LiteParse itself (see scripts/dump_text_tables.rs), or
NAME.json.gz, and defaults to fixtures/text_tables. PDFs default to fixtures/pdf and the
one in fixtures/text_tables, whose pages have tables of all kinds, made at random. -v shows the
first differences of each document.
"""
import concurrent.futures, gzip, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
verbose = "-v" in args
paths = [pathlib.Path(a) for a in args if not a.startswith("-")]
dumps = paths[0] if paths else ROOT / "fixtures/text_tables"
pdfs = paths[1:] or sorted(p for d in ("pdf", "text_tables") for p in (ROOT / "fixtures" / d).glob("*.pdf"))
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
    want = [json.loads(l) for l in read(pdf.stem).split("\n") if l]
    run = subprocess.run([ROOT / "bp", "dump", pdf, "--text-tables"], capture_output=True, text=True, env=env)
    got = [json.loads(l) for l in run.stdout.split("\n") if l]
    notes = []
    if run.returncode or len(want) != len(got):
        notes.append(f"exit {run.returncode}, {len(got)} of {len(want)} lines {run.stderr[-200:]}")
    for i, (w, g) in enumerate(zip(want, got)):
        notes += [f"page {i + 1}: {p} {str(b)[:90]!r} not {str(a)[:90]!r}" for p, a, b in diffs(w, g)]
    return pdf.stem, sum(len(p["tables"]) for p in want), notes


bad = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for name, tables, notes in pool.map(check, pdfs):
        bad += bool(notes)
        print(f"{'DIFF' if notes else 'ok  '} {name}: {tables} tables, {len(notes)} differences")
        if verbose:
            for n in notes[:12]:
                print("       " + n)
sys.exit(bool(bad))
