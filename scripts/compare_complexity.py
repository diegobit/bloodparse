#!/usr/bin/env python3
"""Compare what ./bp says about which pages need OCR, and how hard their layout is, with what LiteParse said.

fixtures/complexity/NAME.json is LiteParse's `is-complex NAME.pdf --compact` for every PDF of the other checks and for
the generated PDFs beside it (which have every reason). For those, NAME.parse.json is its `parse NAME.pdf --no-ocr
--quiet --complexity --format json`. The exit code must be 1 when a page needs OCR, and 0 when none does. To save
them again from a LiteParse build: compare_complexity.py --save LITEPARSE.

Where a bug of LiteParse is fixed here (DIFFERENCES.md), fixtures/fixed/complexity has the file that ./bp must match
instead. To save those from ./bp, by name: compare_complexity.py --save-fixed NAME.json..."""
import json, os, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
DIR = FIXTURES / "complexity"
FIXED = FIXTURES / "fixed/complexity"
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
save = sys.argv[1:2] == ["--save"]
program = os.path.abspath(sys.argv[2]) if save else ROOT / "bp"
save_fixed = sys.argv[2:] if sys.argv[1:2] == ["--save-fixed"] else []


def outputs(pdf):
    """The output and exit code by the name of the saved file, with the exit code there should be."""
    run = subprocess.run([program, "is-complex", pdf, "--compact"], capture_output=True, env=env)
    try:
        code = int(any(page["needs_ocr"] for page in json.loads(run.stdout)))
    except ValueError:
        code = 0
    out = {f"{pdf.stem}.json": (run, code)}
    if pdf.parent == DIR:
        parse = [program, "parse", pdf, "--no-ocr", "--quiet", "--complexity", "--format", "json"]
        out[f"{pdf.stem}.parse.json"] = (subprocess.run(parse, capture_output=True, env=env), 0)
    return out


pdfs = sorted(FIXTURES.rglob("*.pdf"))
bad = 0 if pdfs else 1
for file in FIXED.glob("*"):
    if not (DIR / file.name).exists():
        print(f"{file.name} in fixtures/fixed/complexity has no file of LiteParse's beside it")
        bad += 1
with ThreadPoolExecutor(os.cpu_count()) as pool:
    for pdf, out in zip(pdfs, pool.map(outputs, pdfs)):
        for name, (run, code) in out.items():
            if run.returncode != code:
                print(f"{name}: exit {run.returncode}, not {code} {run.stderr.decode(errors='replace')[-300:]}")
                bad += 1
            elif save:
                (DIR / name).write_bytes(run.stdout)
            else:
                theirs, fixed = (DIR / name).read_bytes(), FIXED / name
                if name in save_fixed:
                    FIXED.mkdir(parents=True, exist_ok=True)
                    fixed.write_bytes(run.stdout)
                ours = fixed.read_bytes() if fixed.exists() else None
                # a file of our own that says what LiteParse says has no reason to be there
                ok = run.stdout == (theirs if ours is None else ours) and ours != theirs
                bad += not ok
                print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ours is None else ' (fixed here, not as LiteParse)'}")
sys.exit(bool(bad))
