#!/usr/bin/env python3
"""Compare the pages ./bp lays out with LiteParse's own: text, items, lines, regions and figures.

Usage: scripts/compare_layout.py [-v]
       scripts/compare_layout.py DUMPS [--markdown] [-v] [PDF...]

Without DUMPS, checks fixtures/pdf against fixtures/layout, laid out as for text and as for
Markdown. DUMPS holds one NAME.json per PDF, a line of JSON per page, from LiteParse itself (see
scripts/dump_layout.rs); NAME.json.gz works too. PDFs default to fixtures/pdf. -v shows the
first differences of each page.
"""
import concurrent.futures, functools, gzip, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
flags = {a for a in args if a.startswith("-")}
paths = [pathlib.Path(a) for a in args if not a.startswith("-")]
pdfs = paths[1:] or sorted((ROOT / "fixtures/pdf").glob("*.pdf"))
layout = ROOT / "fixtures/layout"
runs = [(paths[0], "--markdown" in flags)] if paths else [(layout / "default", False), (layout / "markdown", True)]
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}


# For the Markdown stage only; LiteParse's JSON leaves it out.
INTERNAL = {"script_geom", "first_char"}


def read(dumps, name):
    plain = dumps / f"{name}.json"
    return plain.read_text() if plain.exists() else gzip.open(f"{plain}.gz", "rt").read()


def diffs(want, got, path=""):
    """Paths of the differences, with numbers as close as 32-bit floats printed by two languages
    are. A field that is missing counts as none, empty or 0, as LiteParse leaves some out."""
    if isinstance(want, bool) or isinstance(got, bool) or not want or not got:
        if (want or None) != (got or None):
            yield path, want, got
    elif isinstance(want, (int, float)) and isinstance(got, (int, float)):
        if abs(want - got) > 2e-6 * max(1, abs(want), abs(got)):
            yield path, want, got
    elif isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got):
            yield path + ".length", len(want), len(got)
        for i, (a, b) in enumerate(zip(want, got)):
            yield from diffs(a, b, f"{path}[{i}]")
    elif isinstance(want, dict) and isinstance(got, dict):
        for k in sorted((want.keys() | got.keys()) - INTERNAL):
            yield from diffs(want.get(k), got.get(k), f"{path}.{k}" if path else k)
    elif want != got:
        yield path, want, got


def check(dumps, markdown, pdf):
    want = [json.loads(l) for l in read(dumps, pdf.stem).split("\n") if l]
    run = subprocess.run([ROOT / "bp", "dump", pdf, "--layout", *(["--markdown"] if markdown else [])], capture_output=True, text=True, env=env)
    got = [json.loads(l) for l in run.stdout.split("\n") if l]
    notes, bad_pages, fields = [], abs(len(want) - len(got)), set()
    if run.returncode or bad_pages:
        notes.append(f"exit {run.returncode}, {len(got)} of {len(want)} pages {run.stderr[-200:]}")
    for w, g in zip(want, got):
        # a pair in Rust, a struct in Blood
        g["projected_item_frames"] = [[f["projected"], f["original"]] for f in g.get("projected_item_frames") or []]
        found = list(diffs(w, g))
        bad_pages += bool(found)
        fields |= {p.split(".")[0].split("[")[0] for p, _, _ in found}
        notes += [f"page {w['page_number']}: {p} {str(b)[:90]!r} not {str(a)[:90]!r}" for p, a, b in found[:6]]
    return pdf.stem, len(want), bad_pages, sorted(fields), notes


bad = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for dumps, markdown in runs:
        for name, pages, bad_pages, fields, notes in pool.map(functools.partial(check, dumps, markdown), pdfs):
            bad += bool(notes)
            how = " as Markdown" if markdown else ""
            print(f"{'DIFF' if notes else 'ok  '} {name}{how}: {pages - bad_pages} of {pages} pages the same {fields or ''}".rstrip())
            if "-v" in flags:
                for n in notes:
                    print("       " + n)
sys.exit(bool(bad))
