#!/usr/bin/env python3
"""Compare the text and JSON ./bp prints with the saved LiteParse outputs, byte for byte."""
import difflib, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
bad = 0
for pdf in sorted((ROOT / "fixtures/pdf").glob("*.pdf")):
    for name, extension in (("text", "txt"), ("json", "json")):
        run = subprocess.run([ROOT / "bp", "parse", pdf, "--no-ocr", "--quiet", "--format", name], capture_output=True, env=env)
        want = (ROOT / f"fixtures/expected/{pdf.stem}.{extension}").read_bytes()
        ok = run.returncode == 0 and run.stdout == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}.{extension}: {len(want)} bytes, exit {run.returncode}")
        if not ok:
            a, b = (s.decode(errors="replace").splitlines() for s in (want, run.stdout))
            print("\n".join(list(difflib.unified_diff(a, b, "LiteParse", "bp", n=0, lineterm=""))[:20]), run.stderr.decode(errors="replace")[-300:])
sys.exit(bool(bad))
