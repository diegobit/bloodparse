#!/usr/bin/env python3
"""Compare the text, JSON and Markdown ./bp prints with the saved LiteParse outputs, byte for byte.

The PDFs in fixtures/shapes are read with the glyph shapes in fixtures/shapes/db, which scripts/dump_shapes.rs made; only
their text and JSON are saved. fixtures/markdown has the Markdown of generated PDFs, those of the other checks included.
On a Mac, scripts/without_mac_fonts.sh has to run this, as the saved outputs are those without its fonts.
To compare with a LiteParse build instead of the saved outputs, with the fonts of this system: compare.py --with LITEPARSE [PDF...]"""
import difflib, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
bad = 0
env.pop("LITEPARSE_FONT_DB_DIR", None)
with_shapes = {**env, "LITEPARSE_FONT_DB_DIR": str(ROOT / "fixtures/shapes/db")}
ALL = {"text": "txt", "json": "json", "markdown": "md"}
MARKDOWN = {"markdown": "md"}
cases = [(pdf, ROOT / "fixtures/expected", env, ALL) for pdf in sorted((ROOT / "fixtures/pdf").glob("*.pdf"))]
cases += [(pdf, pdf.parent, with_shapes, {"text": "txt", "json": "json"}) for pdf in sorted((ROOT / "fixtures/shapes").glob("*.pdf"))]
for folder in ("markdown", "text_tables", "ruled_tables", "extras"):
    cases += [(pdf, ROOT / "fixtures/markdown", env, MARKDOWN) for pdf in sorted((ROOT / "fixtures" / folder).glob("*.pdf"))]
reference = None
if sys.argv[1:2] == ["--with"]:
    reference = pathlib.Path(sys.argv[2]).resolve()
    if sys.argv[3:]:
        cases = [(pathlib.Path(pdf), None, env, ALL) for pdf in sys.argv[3:]]
for pdf, saved, env, formats in cases:
    for name, extension in formats.items():
        args = ["parse", pdf, "--no-ocr", "--quiet", "--format", name]
        run = subprocess.run([ROOT / "bp", *args], capture_output=True, env=env)
        want = subprocess.run([reference, *args], capture_output=True, env=env).stdout if reference else (saved / f"{pdf.stem}.{extension}").read_bytes()
        ok = run.returncode == 0 and run.stdout == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}.{extension}: {len(want)} bytes, exit {run.returncode}")
        if not ok:
            a, b = (s.decode(errors="replace").splitlines() for s in (want, run.stdout))
            print("\n".join(list(difflib.unified_diff(a, b, "LiteParse", "bp", n=0, lineterm=""))[:20]), run.stderr.decode(errors="replace")[-300:])
sys.exit(bool(bad))
