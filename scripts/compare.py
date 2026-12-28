#!/usr/bin/env python3
"""Compare ./bp with the saved LiteParse outputs, by word count per PDF."""
import collections, os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Known gaps: words we expect to be missing. Lower these as features land; never raise them.
KNOWN_MISSING = {"filled_acroform": 4}  # form field values are not read yet
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
bad = 0
for pdf in sorted((ROOT / "fixtures/pdf").glob("*.pdf")):
    run = subprocess.run([ROOT / "bp", pdf], capture_output=True, text=True, env=env)
    text = (ROOT / f"fixtures/expected/{pdf.stem}.txt").read_text()
    want = collections.Counter(re.sub(r"^--- Page \d+ ---$", "", text, flags=re.M).split())
    got = collections.Counter(l.split("\t")[-1] for l in run.stdout.splitlines())
    missing, extra = sum((want - got).values()), sum((got - want).values())
    ok = run.returncode == 0 and extra == 0 and missing == KNOWN_MISSING.get(pdf.stem, 0)
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}: want {sum(want.values())}, missing {missing}, extra {extra}, exit {run.returncode}")
sys.exit(bool(bad))
