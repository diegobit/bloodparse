#!/usr/bin/env python3
"""Compare the characters our own PDF reader finds with PDFium's, bit for bit, on every page (`bp dump --letters`).

Takes PDFs and folders of them; without any, those in fixtures. A page that our reader leaves to PDFium is no failure: the
summary says how many there are and why. A page that differs is one, and so is a file on which ./bp stops or takes too long.
    -v             shows every difference, not only the first of each page
    --rounds N     measures the time with N more rounds for each file, on an otherwise idle machine with --jobs 1
    --jobs N       how many files are read at once, else as many as there are processors
    --timeout N    seconds that a file may take (300)
    --json FILE    writes what was found on every page, a line for each file
    --left REASON  lists the files with a page that was left for this reason, such as FontKind
    --layer        lists pages whose size or commands our reader doesn't get as PDFium does, also of those it leaves"""
import argparse, collections, concurrent.futures, json, os, pathlib, signal, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("paths", nargs="*", type=pathlib.Path, default=[ROOT / "fixtures"])
parser.add_argument("-v", action="store_true")
parser.add_argument("--rounds", type=int, default=0)
parser.add_argument("--jobs", type=int, default=os.cpu_count())
parser.add_argument("--timeout", type=float, default=300)
parser.add_argument("--json", type=pathlib.Path)
parser.add_argument("--left", default="")
parser.add_argument("--layer", action="store_true")
options = parser.parse_args()

files = []
for path in options.paths:
    files += sorted(p for p in path.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file()) if path.is_dir() else [path]


def read(path):
    """The pages of a file, what is said of the whole, and what went wrong with ./bp."""
    args = [ROOT / "bp", "dump", "--letters", "--rounds", str(options.rounds), path]
    try:
        run = subprocess.run(args, capture_output=True, env=env, timeout=options.timeout)
    except subprocess.TimeoutExpired:
        return [], None, f"took more than {options.timeout:g} seconds"
    lines = []
    for line in run.stdout.splitlines():
        try:
            lines.append(json.loads(line))
        except ValueError:
            return [], None, "wrote a line that isn't JSON"
    whole = lines.pop() if lines and "page" not in lines[-1] else None
    if run.returncode or not whole:
        how = signal.Signals(-run.returncode).name if run.returncode < 0 else f"exit {run.returncode}"
        return lines, whole, f"{how} after page {len(lines)}: {run.stderr.decode(errors='replace').strip()[-300:]}"
    return lines, whole, None


states, reasons, unopened, layers = (collections.Counter() for _ in range(4))
chars = collections.Counter()
times = collections.Counter()
failed = 0
saved = options.json.open("w") if options.json else None
with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
    for path, (pages, whole, trouble) in zip(files, pool.map(read, files)):
        name = path.relative_to(ROOT) if path.is_absolute() and path.is_relative_to(ROOT) else path
        problems = [trouble] if trouble else []
        if whole:
            if whole["problem"]:
                problems.append(whole["problem"])
            if whole["reason"]:
                unopened[whole["reason"]] += 1
            for key in ("open_ms", "pdfium_open_ms", "pages_ms", "pdfium_pages_ms", "warm_ms", "pdfium_warm_ms"):
                # only the files our reader opened
                times[key] += (whole[key] or 0) if whole["pages"] is not None else 0
        for p in pages:
            states[p["state"]] += 1
            chars[p["state"]] += p["chars"]
            if p["state"] == "left":
                reasons[p["reason"]] += 1
            if p["layer"]:
                layers[p["layer"].split(":")[0]] += 1
                if options.layer or p["state"] == "differs":
                    print(f"     {name} page {p['page']}: {p['layer']}")
            if p["state"] == "differs":
                if not p["differences"]:
                    problems.append(f"page {p['page']}: {p['reason'] or p['layer']}")
                for d in p["differences"][: None if options.v else 1]:
                    problems.append(f"page {p['page']}, character {d['index']}: {d['field']} {d['ours']}, PDFium's {d['pdfium']}, in {d['around']!r}")
        if options.left and any(p["state"] == "left" and p["reason"] == options.left for p in pages):
            print(f"     {name}: {options.left} on {sum(p['reason'] == options.left for p in pages)} of {len(pages)} pages")
        if saved:
            saved.write(json.dumps({"file": str(name), "trouble": trouble, "whole": whole, "pages": pages}) + "\n")
        failed += bool(problems)
        if problems:
            print(f"FAIL {name}: " + "\n       ".join(problems))
if saved:
    saved.close()

total = sum(states.values())
share = lambda n: f"{n:,} ({100 * n / total:.1f}%)" if total else "0"
print(f"{len(files):,} files, {total:,} pages: {share(states['same'])} the same, {share(states['left'])} left to PDFium, {share(states['differs'])} differ")
print(f"characters: {chars['same']:,} on pages that are the same, {chars['left']:,} on those left, {chars['differs']:,} on those that differ")
if reasons:
    print("left because of: " + ", ".join(f"{reason} {n:,}" for reason, n in reasons.most_common()))
if unopened:
    print("of these, files not opened: " + ", ".join(f"{reason} {n:,}" for reason, n in unopened.most_common()))
if layers:
    print("pages whose size or commands our reader doesn't have as PDFium does: " + ", ".join(f"{what} {n:,}" for what, n in layers.most_common()))
if times["pages_ms"]:
    print(f"time for the pages both read: ours {times['pages_ms']:,.0f} ms, PDFium {times['pdfium_pages_ms']:,.0f} ms, {times['pdfium_pages_ms'] / times['pages_ms']:.1f} times as fast")
if times["warm_ms"]:
    print(f"with opening the files, after the first round: ours {times['warm_ms']:,.0f} ms, PDFium {times['pdfium_warm_ms']:,.0f} ms, {times['pdfium_warm_ms'] / times['warm_ms']:.1f} times as fast")
sys.exit(bool(failed))
