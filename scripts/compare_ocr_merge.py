#!/usr/bin/env python3
"""Compare what ./bp makes of merging OCR results into pages with what LiteParse makes of it: the pages after the
merge, the pages after layout with their boxes turned back, the Markdown and the error.

Usage: scripts/compare_ocr_merge.py [-v] [CASES OUTPUT]

CASES holds a case on each line, and OUTPUT what LiteParse writes for them (see scripts/dump_ocr_merge.rs); both may
end in .gz. They default to those in fixtures/ocr_merge, whose pages and results are made up. -v shows the first
differences of each case.

Where a bug of LiteParse is fixed here (DIFFERENCES.md), fixtures/fixed/ocr_merge.jsonl.gz has what ./bp must make of a
case instead. To save those from ./bp, by number: compare_ocr_merge.py --save-fixed CASE...
"""
import gzip, json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
save_fixed = [int(a) for a in sys.argv[2:]] if sys.argv[1:2] == ["--save-fixed"] else []
paths = [pathlib.Path(a) for a in sys.argv[1:] if not a.startswith("-") and not save_fixed]
FIXED = ROOT / "fixtures/fixed/ocr_merge.jsonl.gz"
folder = ROOT / "fixtures/ocr_merge"
cases, output = paths or (folder / "cases.jsonl.gz", folder / "output.jsonl.gz")
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
# LiteParse's JSON leaves these out; `faint` has the second
INTERNAL = {"script_geom", "ocr_faint", "first_char"}


def read(path):
    return (gzip.open(path) if path.suffix == ".gz" else open(path, "rb")).read()


def diffs(want, got, path=""):
    """Paths of the differences. A field that is missing counts as none, empty or 0, as LiteParse leaves some out."""
    if not want or not got:
        if (want or None) != (got or None):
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


with tempfile.NamedTemporaryFile(suffix=".jsonl") as f:
    f.write(read(cases))
    f.flush()
    run = subprocess.run([ROOT / "bp", "dump", "--ocr-merge", f.name], capture_output=True, env=env)
want, got = ([json.loads(l) for l in text.splitlines() if l] for text in (read(output), run.stdout))
# the cases of our own only belong to the saved ones
ours = {} if paths or not FIXED.exists() else {o["case"]: o["output"] for o in map(json.loads, read(FIXED).splitlines())}
bad = 0
for i, (w, g) in enumerate(zip(want, got)):
    for p in g["parsed"]:
        # a pair in Rust, a struct in Blood
        p["projected_item_frames"] = [[f["projected"], f["original"]] for f in p.get("projected_item_frames") or []]
    if i + 1 in save_fixed:
        ours[i + 1] = g
    found = list(diffs(ours.get(i + 1, w), g))
    if i + 1 in ours and not any(diffs(w, ours[i + 1])):
        found.append(("fixtures/fixed", "something else than LiteParse's", "the same"))
    bad += bool(found)
    if found and "-v" in sys.argv:
        print(f"case {i + 1}:")
        for p, a, b in found[:6]:
            print(f"    {p}: {str(b)[:90]!r} not {str(a)[:90]!r}")
if run.returncode or len(want) != len(got) or not want:
    print(f"exit {run.returncode}, {len(got)} of {len(want)} cases {run.stderr[-300:].decode(errors='replace')}")
    bad += 1
if save_fixed:
    FIXED.parent.mkdir(exist_ok=True)
    lines = [json.dumps({"case": n, "output": o}, ensure_ascii=False) + "\n" for n, o in sorted(ours.items())]
    FIXED.write_bytes(gzip.compress("".join(lines).encode(), mtime=0))
note = f", {len(ours)} of them as fixed here, not as LiteParse" if ours else ""
print(f"{'DIFF' if bad else 'ok  '} {len(want) - bad} of {len(want)} cases the same{note}")
sys.exit(bool(bad))
