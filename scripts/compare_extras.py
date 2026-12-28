#!/usr/bin/env python3
"""Compare the opt-in extras (annotations, form fields, structure tree, vector graphics, XFA, content
bounds, image files) and the document metadata ./bp gives with what LiteParse gave for fixtures/extras.

NAME.json is LiteParse's `parse NAME.pdf --no-ocr --quiet --format json` with OPTIONS, NAME.images the
SHA-256 of each file it wrote, and NAME.meta.json the output of scripts/dump_metadata.rs. To save them again
from a LiteParse build: compare_extras.py --save LITEPARSE DUMP_METADATA."""
import hashlib, json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/extras"
OPTIONS = ["--extract-annotations", "--extract-form-fields", "--extract-structure-tree", "--extract-vector-graphics",
           "--extract-xfa-packets", "--extract-content-bounds", "--extract-images", "--image-output-dir", "images"]
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}


def outputs(program, metadata, pdf):
    """What a program gives for a PDF, by the extension of the saved file."""
    with tempfile.TemporaryDirectory() as where:
        run = subprocess.run([program, "parse", pdf, "--no-ocr", "--quiet", "--format", "json", *OPTIONS], capture_output=True, env=env, cwd=where)
        files = sorted(f for f in pathlib.Path(where).rglob("*") if f.is_file())
        images = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files)
    meta = subprocess.run([*metadata, pdf], capture_output=True, env=env)
    for r in (run, meta):
        if r.returncode:
            print(f"{pdf.name}: exit {r.returncode} {r.stderr.decode(errors='replace')[-300:]}")
    return {"json": run.stdout, "images": images.encode(), "meta.json": meta.stdout}


bad = 0
save = sys.argv[1:2] == ["--save"]
for pdf in sorted(DIR.glob("*.pdf")):
    if save:
        for extension, data in outputs(os.path.abspath(sys.argv[2]), [os.path.abspath(sys.argv[3])], pdf).items():
            (DIR / f"{pdf.stem}.{extension}").write_bytes(data)
        continue
    for extension, got in outputs(ROOT / "bp", [ROOT / "bp", "dump", "--metadata"], pdf).items():
        want = (DIR / f"{pdf.stem}.{extension}").read_bytes()
        ok = json.loads(got or "null") == json.loads(want) if extension == "meta.json" else got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}.{extension}: {len(want)} bytes")
sys.exit(bool(bad))
