#!/usr/bin/env python3
"""Compare the pages ./bp reads with LiteParse's own, field by field.

Usage: scripts/compare_items.py [-v]
       scripts/compare_items.py DUMPS [--markdown] [-v] [PDF...]

Without DUMPS, checks fixtures/pdf against fixtures/items, read as for text and as for Markdown.
DUMPS holds one NAME.json per PDF, a line of JSON per page, from LiteParse itself (see
scripts/dump_items.rs). PDFs default to fixtures/pdf. -v shows each difference.
"""
import concurrent.futures, functools, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
flags = {a for a in args if a.startswith("-")}
paths = [pathlib.Path(a) for a in args if not a.startswith("-")]
pdfs = paths[1:] or sorted((ROOT / "fixtures/pdf").glob("*.pdf"))
items_dir = ROOT / "fixtures/items"
runs = [(paths[0], "--markdown" in flags)] if paths else [(items_dir / "default", False), (items_dir / "markdown", True)]
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}


# A field for the layout step, which LiteParse's JSON leaves out.
INTERNAL = {"script_geom", "first_char"}


def same(a, b):
    """Equal, with numbers as close as 32-bit floats printed by two languages are."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return (a or None) == (b or None)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 2e-4 * max(1, abs(a), abs(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return all(same(a.get(k) or None, b.get(k) or None) for k in a.keys() | b.keys())
    return a == b


def check(dumps, markdown, pdf):
    want = [json.loads(l) for l in (dumps / f"{pdf.stem}.json").read_text().split("\n") if l]
    run = subprocess.run([ROOT / "bp", "dump", pdf, *(["--markdown"] if markdown else [])], capture_output=True, text=True, env=env)
    got = [json.loads(l) for l in run.stdout.split("\n") if l]
    notes, items, bad_items, fields = [], 0, 0, {}
    if run.returncode or len(got) != len(want):
        notes.append(f"exit {run.returncode}, {len(got)} of {len(want)} pages {run.stderr[-200:]}")
    for w, g in zip(want, got):
        a, b = w.pop("text_items", []), g.pop("text_items", [])
        items += len(a)
        if len(a) != len(b):
            notes.append(f"page {w['page_number']}: {len(b)} items, not {len(a)}")
        bad_items += abs(len(a) - len(b))
        for x, y in zip(a, b):
            diff = [k for k in sorted((x.keys() | y.keys()) - INTERNAL) if not same(x.get(k) or None, y.get(k) or None)]
            bad_items += bool(diff)
            for k in diff:
                fields[k] = fields.get(k, 0) + 1
            if diff and len(notes) < 12:
                notes.append(f"page {w['page_number']}: " + "; ".join(f"{k} {str(y.get(k))[:90]} not {str(x.get(k))[:90]}" for k in diff[:3]))
        for k in sorted(w.keys() | g.keys()):
            if not same(w.get(k) or None, g.get(k) or None):
                fields["page." + k] = fields.get("page." + k, 0) + 1
                x, y = w.get(k), g.get(k)
                if len(notes) < 12:
                    n = lambda v: len(v) if isinstance(v, list) else str(v)[:60]
                    notes.append(f"page {w['page_number']}: {k} {n(y)} not {n(x)}")
    return pdf.stem, items, bad_items, fields, notes


bad = 0
with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    for dumps, markdown in runs:
        for name, items, bad_items, fields, notes in pool.map(functools.partial(check, dumps, markdown), pdfs):
            ok = not (bad_items or fields or notes)
            bad += not ok
            how = " as Markdown" if markdown else ""
            print(f"{'ok  ' if ok else 'DIFF'} {name}{how}: {items - bad_items} of {items} items the same {fields or ''}".rstrip())
            if "-v" in flags:
                for n in notes:
                    print("     " + n)
sys.exit(bool(bad))
