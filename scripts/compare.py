#!/usr/bin/env python3
"""Compare the text and JSON ./bp prints with the saved LiteParse outputs, byte for byte.

The PDFs in fixtures/shapes are read with the glyph shapes in fixtures/shapes/db, which scripts/dump_shapes.rs made."""
import difflib, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
bad = 0
env.pop("LITEPARSE_FONT_DB_DIR", None)
with_shapes = {**env, "LITEPARSE_FONT_DB_DIR": str(ROOT / "fixtures/shapes/db")}
cases = [(pdf, ROOT / "fixtures/expected", env) for pdf in sorted((ROOT / "fixtures/pdf").glob("*.pdf"))]
cases += [(pdf, pdf.parent, with_shapes) for pdf in sorted((ROOT / "fixtures/shapes").glob("*.pdf"))]
for pdf, saved, env in cases:
    for name, extension in (("text", "txt"), ("json", "json")):
        run = subprocess.run([ROOT / "bp", "parse", pdf, "--no-ocr", "--quiet", "--format", name], capture_output=True, env=env)
        want = (saved / f"{pdf.stem}.{extension}").read_bytes()
        ok = run.returncode == 0 and run.stdout == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}.{extension}: {len(want)} bytes, exit {run.returncode}")
        if not ok:
            a, b = (s.decode(errors="replace").splitlines() for s in (want, run.stdout))
            print("\n".join(list(difflib.unified_diff(a, b, "LiteParse", "bp", n=0, lineterm=""))[:20]), run.stderr.decode(errors="replace")[-300:])
sys.exit(bool(bad))
